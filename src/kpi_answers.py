"""The BI dashboard's answers (td-20261222084704024462; plan docs/notes/2026-12-23-bi-dashboard-plan.md): ONE module behind both the dashboard's
API and aito-agent-frame's MCP tool, so both give the same answer from the same code.

The client is INJECTED as `query(op, body) -> dict` (aito-agent-frame's shape): the tool's offline tests feed canned answers in, and the read-only
key stays on the caller's side. Every answer says what kind of answer it is: "counted" (a sum over the shop's rows), "arithmetic" (a formula over
its own history), or "aito" (a prediction, with its $p and evidence). Wrong choices are refused with the choices (KpiChoiceError).

The KPI definitions are this repo's own, not new ones:
  revenue, orders  orders.total_eur and the order count by month (overview_service.shop_totals);
  aov              revenue / orders;
  margin           gross profit of kept (not returned) lines: (the line's price from its product state − the unit cost) × qty (customer_profit);
  churn            among the customers who ordered in a month, the share with churned_in_3_months; counted only up to churn_risk.LABEL_KNOWN_UNTIL,
                   because a later month's follow-up is not known yet (churn_risk's own reason).
A segment is a property of the CUSTOMER: channel (first_source) or pets (the household).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import asdict
from typing import Callable

from src.churn_risk import LABEL_KNOWN_UNTIL

Query = Callable[[str, dict], dict]

KPIS = ["revenue", "margin", "orders", "aov", "churn"]
KPI_WORD = {"revenue": "revenue", "margin": "margin", "orders": "orders", "aov": "the average order", "churn": "churn"}
SEGMENT_FIELDS = {"channel": "first_source", "pets": "pets"}   # the segment's name -> the customers column
PAGE = 5_000
# `customers.pets` is nullable: a household that declared no pets has no value. It is a segment value of its own (the name ADR 0033 and
# scripts/next_basket_eval.py use), so a pets filter never silently leaves those customers out (most of the shop: 1,792 of 3,000 in the fixtures)
MISSING_VALUE = {"pets": "no declared pets"}


def _value(customer: dict, name: str) -> str | None:
    v = customer.get(SEGMENT_FIELDS[name])
    return str(v) if v not in (None, "") else MISSING_VALUE.get(name)


class KpiChoiceError(ValueError):
    """A KPI or segment that is not one of the choices; the message lists them (a teaching error for the agent tool)."""


class KpiReadError(RuntimeError):
    """A read that came back short: a figure is never drawn from part of the rows."""


def read_rows(query: Query, table: str, fields: list[str], page: int = PAGE) -> list[dict]:
    """Every row of `table` (only `fields`), paged by offset; a page shorter than asked before the total is reached raises."""
    rows: list[dict] = []
    while True:
        answer = query("_search", {"from": table, "select": fields, "limit": page, "offset": len(rows)})
        hits, total = answer.get("hits"), answer.get("total")
        if not isinstance(hits, list) or not isinstance(total, int):
            raise KpiReadError(f"{table}: the answer has no hits list or total: {str(answer)[:120]}")
        rows.extend(hits)
        if len(rows) >= total:
            return rows
        if len(hits) < page:
            raise KpiReadError(f"only {len(rows)} of {total} {table} rows were read")


def kpis(query: Query) -> dict:
    """The fixed choices: the KPIs, and each segment field with its values as they are in the data (sorted)."""
    customers = read_rows(query, "customers", ["customer_id", *SEGMENT_FIELDS.values()])
    return {"kpis": list(KPIS),
            "segments": _choices(customers)}


def _choices(customers: list[dict]) -> dict:
    return {name: sorted({v for c in customers if (v := _value(c, name)) is not None}) for name in SEGMENT_FIELDS}


def _check(kpi: str, segment: dict | None, choices: dict) -> None:
    if kpi not in KPIS:
        raise KpiChoiceError(f"kpi {kpi!r} is not one of: {', '.join(KPIS)}")
    for name, value in (segment or {}).items():
        if name not in SEGMENT_FIELDS:
            raise KpiChoiceError(f"segment {name!r} is not one of: {', '.join(SEGMENT_FIELDS)}")
        if str(value) not in choices[name]:
            raise KpiChoiceError(f"{name} {value!r} is not one of: {', '.join(choices[name])}")


def kpi_series(query: Query, kpi: str, segment: dict | None = None, page: int = PAGE) -> dict:
    """The KPI by month, for every customer or one segment's ({field: value}). Counted."""
    customers = read_rows(query, "customers", ["customer_id", *SEGMENT_FIELDS.values()], page)
    choices = _choices(customers)
    _check(kpi, segment, choices)
    keep = {c["customer_id"] for c in customers if all(_value(c, n) == str(v) for n, v in (segment or {}).items())}

    if kpi == "churn":
        base: dict[str, list[int]] = defaultdict(lambda: [0, 0])   # month -> [buyers, of whom churned]
        for r in read_rows(query, "customer_months", ["customer_id", "month", "purchases", "churned_in_3_months"], page):
            if r["customer_id"] in keep and r["purchases"] > 0 and r["month"] <= LABEL_KNOWN_UNTIL:
                base[r["month"]][0] += 1
                base[r["month"]][1] += r["churned_in_3_months"] is True
        points = [{"month": m, "value": round(c / n, 4), "n": n} for m, (n, c) in sorted(base.items())]
        return {"kpi": kpi, "segment": segment or {}, "kind": "counted", "points": points}

    orders = [o for o in read_rows(query, "orders", ["order_id", "customer_id", "month", "total_eur"], page) if o["customer_id"] in keep]
    month_of = {o["order_id"]: o["month"] for o in orders}
    if kpi == "margin":
        by_month: dict[str, float] = defaultdict(float)
        for order_id, amount in _margin_lines(query, month_of, page):
            by_month[month_of[order_id]] += amount
        points = [{"month": m, "value": round(v, 2)} for m, v in sorted(by_month.items())]
        return {"kpi": kpi, "segment": segment or {}, "kind": "counted", "points": points}

    count: dict[str, int] = defaultdict(int)
    revenue: dict[str, float] = defaultdict(float)
    for o in orders:
        count[o["month"]] += 1
        revenue[o["month"]] += float(o["total_eur"])
    value = {"orders": lambda m: count[m], "revenue": lambda m: round(revenue[m], 2), "aov": lambda m: round(revenue[m] / count[m], 2)}[kpi]
    return {"kpi": kpi, "segment": segment or {}, "kind": "counted", "points": [{"month": m, "value": value(m)} for m in sorted(count)]}


def _margin_lines(query: Query, orders: dict, page: int = PAGE) -> list[tuple[str, float]]:
    """(order id, gross profit) of each kept line of the given orders: (the price of its product state − the unit cost) × qty; a returned line
    has none. The one definition of margin, for the series and for why it moved."""
    price = {s["product_state_id"]: float(s["price_eur"]) for s in read_rows(query, "product_states", ["product_state_id", "price_eur"], page)}
    cost = {i["sku"]: float(i["unit_cost_eur"]) for i in read_rows(query, "inventory", ["sku", "unit_cost_eur"], page)}
    return [(ln["order_id"], (price[ln["product_state"]] - cost[ln["product_sku"]]) * int(ln["qty"]))
            for ln in read_rows(query, "order_lines", ["order_id", "product_sku", "qty", "returned", "product_state"], page)
            if ln["order_id"] in orders and not ln["returned"]]


# ── top drivers (CPO 23.12: built before why_moved, on the reused modules, unchanged) ──

MIN_ROWS = 20   # aito-why's floor: a driver from fewer customers is shown as not enough, never as a finding
NOT_YET = "are not measured yet; how the latest month's change splits by channel and pet household is under \"why it moved\""


def drivers(client, kpi: str, segment: dict | None = None, top: int = 3) -> dict:
    """The KPI's top drivers. Churn: churn_drivers (Aito `_relate` of churned customers to profile fields, and tenure bands), shop-wide, reused
    unchanged; each driver with its n and `enough` (n >= MIN_ROWS). Not built yet, and said so (available: false, an empty list): drivers by segment,
    and the drivers of revenue, margin, orders and AOV. `client` is the app's AitoClient (the reused module's own interface)."""
    if kpi not in KPIS:
        raise KpiChoiceError(f"kpi {kpi!r} is not one of: {', '.join(KPIS)}")
    base = {"kpi": kpi, "segment": segment or {}, "kind": "aito"}
    if kpi != "churn":
        return {**base, "available": False, "reason": f"Drivers of {KPI_WORD[kpi]} {NOT_YET}.", "drivers": []}
    if segment:
        return {**base, "available": False, "reason": "Churn drivers are measured over the whole shop; by segment they are not built yet.", "drivers": []}
    from src.churn_drivers import get_churn_drivers   # the reused module, unchanged
    found = get_churn_drivers(client)
    rows = [{"field": d.field, "value": d.value, "lift": d.lift, "churn_rate": d.churn_rate, "churn_rate_overall": d.churn_rate_overall,
             "n": d.customers, "enough": d.customers >= MIN_ROWS} for d in found.drivers[:top]]
    return {**base, "available": True, "drivers": rows, "fields_without_effect": found.fields_without_effect,
            "evidence": "Aito _relate of churned customers to each profile field (lift = the value's churn rate / the shop's), and churn counted per tenure band"}


# ── forecast (churn: Aito's own scores, reused; the rest waits for aito_why.seasonal_range, one implementation) ──

def _months_between(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _seasonal(query: Query, kpi: str, segment: dict | None, base: dict) -> dict:
    """Revenue, margin, orders, AOV: aito_why.seasonal_range (the /cfo method: the same month a year earlier scaled by the recent trend, the range
    from the method's own replayed errors; one implementation, pinned in pyproject). Arithmetic, not an Aito prediction. P(next month above this
    month) = the share of the replayed actual/forecast ratios r with (next month's point × r) above this month's value. AOV is a ratio, so a month
    with no orders cannot count as 0: it is forecast only when every month of its history has orders."""
    from aito_why import seasonal_range
    points = kpi_series(query, kpi, segment)["points"]
    series = {p["month"]: float(p["value"]) for p in points}
    note = "Arithmetic, from the shop's own history: not an Aito prediction."
    out = {**base, "kind": "arithmetic", "method_note": note}
    if not series:
        return {**out, "available": False, "reason": "No months with data in this selection."}
    if kpi == "aov" and set(_months_between(min(series), max(series))) - set(series):
        return {**out, "available": False, "reason": "AOV is a ratio, so it is forecast only when every month of its history has orders; this selection has months without any."}
    last = max(series)
    got = seasonal_range(series, last)
    if not got["months"]:
        return {**out, "available": False, "reason": got["reason"].capitalize() + "."}
    ratios = got["ratios_replayed"]
    first = got["months"][0]
    above = sum(first["point"] * r > series[last] for r in ratios)
    p_above = round(above / len(ratios), 3) if ratios else None
    # the share comes from few replayed months: the count goes with it, so "1.0" is never read as certainty (9 of 9 is not a guarantee)
    return {**out, "available": True, "method": got["method"], "last_month": last, "months": got["months"], "errors_replayed": got["errors_replayed"],
            "p_next_above_this_month": p_above, "p_basis": f"{above} of {len(ratios)} replayed months",
            "n": got["errors_replayed"], "enough": got["errors_replayed"] >= 6}


# ── the churn scores, once per data release (td-20261224134954634400) ──
#
# The forecast and the actions each need every active customer's score (2,034 `_predict`s in ~21 batches); on a cold engine the two scoring
# at once made the churn panel 11-34 s (24.12). Kept like the analytics sections: src/cache scopes the key to the backend's namespace, and the
# release gate drops the memory layer when the data changes; the label month in the key is the code's side of a release. Stored as plain
# dicts, so a row from the persistent layer (JSON) gives the same ScoredCustomers.

CHURN_SCORES_TTL = 6 * 3600
# A request that finds the warm-up scoring waits for it (half the engine work, never slower) but at most this long, then scores on its own:
# a hung background job must never hang a visitor (CPO 24.12). A cold scoring measured 11.5-12.7 s on a quiet 4-CPU box.
CHURN_SCORES_WAIT_S = 20.0


def churn_scores_key(release=None) -> str:
    """The key carries the release (data/release-env.json): the gate drops only the MEMORY layer on a new release, so without it the warm-up
    after a release could read the previous release's scores back from the persistent layer."""
    from src import churn_risk
    return f"kpi:churn-scores:{churn_risk.LATEST_MONTH}:{_release_fingerprint(release)}"


def _release_fingerprint(release=None) -> str:
    import hashlib
    import json

    from src.release_file import load_release
    release = release or load_release()
    return hashlib.sha256(json.dumps(release.to_dict(), sort_keys=True).encode()).hexdigest()[:12]


def churn_actions_key(pets: str | None, top: int, release=None) -> str:
    """The churn actions answer (the 20 shown customers' rankings, 2-3 s) per pets segment and top, kept like the scores it is built from."""
    from src import churn_risk
    return f"kpi:churn-actions:{churn_risk.LATEST_MONTH}:{_release_fingerprint(release)}:{pets or '*'}:{top}"


def warm_churn_scores(client) -> int:
    """Score the active customers into the cache (src/cache_warmup.warm_all, in its background thread when the release gate turns ready), and
    rank the whole shop's churn actions from them, so the first visitor of the churn panel after a start or a release pays neither. Returns how
    many customers were scored."""
    n = len(_active_scores(client))
    actions(client, "churn")
    return n


def _active_scores(client) -> list:
    from src import cache, churn_risk
    rows = cache.get_or_compute(churn_scores_key(), lambda: [asdict(s) for s in churn_risk.score_active_customers(client)], ttl=CHURN_SCORES_TTL,
                                wait_s=CHURN_SCORES_WAIT_S)
    return [churn_risk.ScoredCustomer(**r) for r in rows]


def forecast(client, kpi: str, segment: dict | None = None, query: Query | None = None) -> dict:
    """The KPI's next-period forecast. Churn: each active customer's own P(no order in the three months after their latest order) from Aito
    (churn_risk.score_active_customers, unchanged, once per release: _active_scores), summed by retention_service.risk_summary (unchanged) into the expected number of leavers, with a
    95 % interval from Σp(1−p) under independence. By pets (no declared pets is a value). Not built yet, and said so: by channel, and revenue,
    margin, orders and AOV: the seasonal range of aito_why (see _seasonal)."""
    if kpi not in KPIS:
        raise KpiChoiceError(f"kpi {kpi!r} is not one of: {', '.join(KPIS)}")
    base = {"kpi": kpi, "segment": segment or {}}
    if kpi != "churn":
        if query is None:
            raise ValueError("forecast of a counted KPI needs the injected query")
        return _seasonal(query, kpi, segment, base)
    unknown = [n for n in (segment or {}) if n != "pets"]
    if unknown:
        if any(n not in SEGMENT_FIELDS for n in unknown):
            raise KpiChoiceError(f"segment {unknown[0]!r} is not one of: {', '.join(SEGMENT_FIELDS)}")
        return {**base, "kind": "aito", "available": False, "reason": "The churn forecast by channel is not built yet; by pets it is."}
    from src import churn_risk
    from src.retention_service import risk_summary
    scored = _active_scores(client)
    want = (segment or {}).get("pets")
    ps = [s.risk_p for s in scored if want is None or (s.pets if s.pets not in (None, "") else MISSING_VALUE["pets"]) == want]
    summary = risk_summary(ps)
    n, expected = len(ps), sum(ps)
    se = math.sqrt(sum(p * (1 - p) for p in ps))
    return {**base, "kind": "aito", "available": True, "horizon": "the next three months",
            "active_customers": n, "expected_to_leave": round(expected, 1), "likely_to_leave": summary["likely_to_leave"],
            "interval": [round(max(0.0, expected - 1.96 * se), 1), round(min(float(n), expected + 1.96 * se), 1)],
            "interval_note": "a 95 % range if customers leave independently of each other",
            "risk_deciles": summary["risk_deciles"], "n": n, "enough": n >= MIN_ROWS,
            "evidence": "Aito _predict churned_in_3_months for each active customer's latest order (the population: months whose follow-up is known)"}


# ── actions (churn: the Retention page's own customers and its own per-customer ranking, reused; no other KPI has recorded actions) ──

def actions(client, kpi: str, segment: dict | None = None, top: int = 3) -> dict:
    """Which action is best for how many of the likely leavers. The customers are the Retention page's (retention_service.at_risk_shown: the likely
    leavers, p >= LIKELY, with the most spend at risk), within the pets segment when one is given; each one's actions are ranked by
    retention_actions.ranked_actions_for (Aito's _predict of an order in 30 days after the action against none, net of the action's cost), both
    unchanged. Per action: for how many it is best, what it adds over no action for them in euros, and its mean lift in P(order). "No action" is
    counted like any action. Aito's estimate from the shop's recorded actions, not an experiment's measurement. Other KPIs, and churn by channel,
    say they are not available."""
    if kpi not in KPIS:
        raise KpiChoiceError(f"kpi {kpi!r} is not one of: {', '.join(KPIS)}")
    base = {"kpi": kpi, "segment": segment or {}, "actions": []}
    if kpi != "churn":
        return {**base, "kind": "aito", "available": False,
                "reason": f"No action has been recorded for {KPI_WORD[kpi]}: the shop's recorded actions are the ones for bringing customers back, so actions are answered for churn."}
    unknown = [n for n in (segment or {}) if n != "pets"]
    if unknown:
        if any(n not in SEGMENT_FIELDS for n in unknown):
            raise KpiChoiceError(f"segment {unknown[0]!r} is not one of: {', '.join(SEGMENT_FIELDS)}")
        return {**base, "kind": "aito", "available": False, "reason": "Churn actions by channel are not built yet; by pets they are."}
    from src import cache, churn_risk, retention_actions, retention_service
    want = (segment or {}).get("pets")

    def compute() -> dict:
        likely = [c for c in _active_scores(client) if c.risk_p >= churn_risk.LIKELY
                  and (want is None or (c.pets if c.pets not in (None, "") else MISSING_VALUE["pets"]) == want)]
        _, shown = retention_service.at_risk_shown(client, likely)
        ranked = retention_actions.ranked_actions_for(client, [c.customer_id for c in shown]) if shown else {}
        best: dict[str, list] = {}
        for c in shown:
            first = ranked[c.customer_id].options[0]
            best.setdefault(first.label, []).append(first)
        rows = [{"label": label, "best_for": len(opts), "net_vs_none_eur": round(sum(sorted(o.net_vs_none_eur for o in opts)), 2),
                 "mean_purchase_lift_p": round(sum(sorted(o.purchase_lift_p for o in opts)) / len(opts), 3)} for label, opts in best.items()]
        rows.sort(key=lambda r: (-r["best_for"], -r["net_vs_none_eur"], r["label"]))
        return {**base, "kind": "aito", "available": True, "actions": rows[:top], "customers_ranked": len(shown), "likely_to_leave": len(likely),
                "n": len(shown), "enough": len(shown) >= MIN_ROWS,
                "evidence": (f"For the {len(shown)} likely leavers with the most spend at risk (the Retention page's list): Aito _predict of an order "
                             "in 30 days after each action against no action, net of its cost, from the shop's recorded actions; not an experiment's "
                             "measurement")}

    return cache.get_or_compute(churn_actions_key(want, top), compute, ttl=CHURN_SCORES_TTL, wait_s=CHURN_SCORES_WAIT_S)


# ── why it moved (the exact split from aito_why, one implementation with the accounting demo's /cfo; the Aito lift waits for a month selector) ──

SPLIT_KPIS = ("revenue", "margin", "orders")
NO_SEGMENT_VALUE = "no value"
# Why not yet (for the code's reader, not the page): aito_why's lift selects a month by a YYYY-MM-DD date field, and on this shop's YYYY-MM month
# field that range selects the FOLLOWING month's rows, silently (measured by the accounting lane on v2.14.1, 24.12). It waits for the package's
# month-field option (aito-accounting-demo #143, held for Antti).
UNUSUAL_NOT_YET = "Aito's view of what is unusual this month is not built for this shop's orders yet"


def why_moved(query: Query, kpi: str, month: str, segment: dict | None = None, top: int = 3, page: int = PAGE) -> dict:
    """The change of `month` from the month before, split exactly (whole cents) by each segment field not fixed by `segment`, with
    aito_why.split_change, over the same rows kpi_series sums (so the parts add up to the series' own change). Each field's top moves by size;
    `values` says how many values the field has, so a cut list is visible. Counted. AOV and churn are ratios, not sums: available false. The month
    must have a month before it in the data; otherwise KpiChoiceError lists the months that do."""
    from aito_why import cents, shift_month, split_change
    customers = read_rows(query, "customers", ["customer_id", *SEGMENT_FIELDS.values()], page)
    _check(kpi, segment, _choices(customers))
    orders_all = read_rows(query, "orders", ["order_id", "customer_id", "month", "total_eur"], page)
    months = sorted({o["month"] for o in orders_all})
    answerable = [m for m in months if shift_month(m, -1) in months]
    if month not in answerable:
        raise KpiChoiceError(f"month {month!r} has no month before it in the data; one of: {', '.join(answerable)}")
    base = {"kpi": kpi, "segment": segment or {}, "month": month, "previous_month": shift_month(month, -1), "kind": "counted",
            "unusual": {"kind": "aito", "available": False, "reason": UNUSUAL_NOT_YET + "."}}
    if kpi not in SPLIT_KPIS:
        return {**base, "available": False, "by": {},
                "reason": f"{KPI_WORD[kpi][0].upper()}{KPI_WORD[kpi][1:]} is a ratio, not a sum of parts, so its change cannot be split exactly; "
                          + ("see revenue and orders." if kpi == "aov" else "see its drivers.")}
    attrs = {c["customer_id"]: {n: _value(c, n) or NO_SEGMENT_VALUE for n in SEGMENT_FIELDS} for c in customers}
    keep = {c["customer_id"] for c in customers if all(_value(c, n) == str(v) for n, v in (segment or {}).items())}
    orders = {o["order_id"]: o for o in orders_all if o["customer_id"] in keep}
    if kpi == "margin":
        amounts = _margin_lines(query, orders, page)
    else:
        amounts = [(oid, float(o["total_eur"]) if kpi == "revenue" else 1) for oid, o in orders.items()]
    rows = [{"month": orders[oid]["month"], "amount": amount, **attrs[orders[oid]["customer_id"]]} for oid, amount in amounts]
    total = {m: sum(cents(r["amount"]) for r in rows if r["month"] == m) / 100 for m in (month, base["previous_month"])}
    by, values = {}, {}
    for name in SEGMENT_FIELDS:
        if name in (segment or {}):
            continue
        parts = split_change(rows, month, name, month_of=lambda r: r["month"], amount="amount")
        by[name] = [{"value": d["key"], "this_month": d["this_month"], "previous_month": d["previous_month"], "change": d["change"]} for d in parts[:top]]
        values[name] = len(parts)
    return {**base, "available": True, "this_month": total[month], "previous": total[base["previous_month"]],
            "change": round(total[month] - total[base["previous_month"]], 2), "by": by, "values": values,
            "evidence": "the shop's own rows, summed in whole cents and split by each segment field (aito_why.split_change); the parts add up to the change"}

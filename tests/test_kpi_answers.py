"""The BI dashboard's answers (td-20261222084704024462; plan docs/notes/2026-12-23-bi-dashboard-plan.md), step 2: the KPI list and the KPI
series, from the definitions this repo already uses (overview: revenue and orders from orders.total_eur; customer_profit: gross profit of kept
lines; churn_risk: churned_in_3_months, counted only up to LABEL_KNOWN_UNTIL). The client is INJECTED as `query(op, body) -> dict` (aito-agent-frame's
shape), so the agent tool and the API call the same functions on the same data.
"""

from __future__ import annotations

import pytest

from src import kpi_answers as ka

CUSTOMERS = [
    {"customer_id": "C1", "first_source": "paid_search", "pets": "cat"},
    {"customer_id": "C2", "first_source": "email", "pets": "dog"},
    {"customer_id": "C3", "first_source": "paid_search", "pets": "dog"},
]
ORDERS = [
    {"order_id": "O1", "customer_id": "C1", "month": "2025-11", "total_eur": 30.0},
    {"order_id": "O2", "customer_id": "C2", "month": "2025-11", "total_eur": 50.0},
    {"order_id": "O3", "customer_id": "C3", "month": "2025-12", "total_eur": 20.0},
    {"order_id": "O4", "customer_id": "C1", "month": "2025-12", "total_eur": 40.0},
]
LINES = [
    {"order_id": "O1", "product_sku": "A", "qty": 2, "returned": False, "product_state": "A-2025-11"},
    {"order_id": "O2", "product_sku": "B", "qty": 1, "returned": False, "product_state": "B-2025-11"},
    {"order_id": "O2", "product_sku": "A", "qty": 1, "returned": True, "product_state": "A-2025-11"},   # returned: no margin
    {"order_id": "O3", "product_sku": "A", "qty": 1, "returned": False, "product_state": "A-2025-12"},
    {"order_id": "O4", "product_sku": "B", "qty": 2, "returned": False, "product_state": "B-2025-12"},
]
STATES = [
    {"product_state_id": "A-2025-11", "price_eur": 10.0}, {"product_state_id": "A-2025-12", "price_eur": 9.0},
    {"product_state_id": "B-2025-11", "price_eur": 50.0}, {"product_state_id": "B-2025-12", "price_eur": 20.0},
]
INVENTORY = [{"sku": "A", "unit_cost_eur": 4.0}, {"sku": "B", "unit_cost_eur": 30.0}]
MONTHS = [
    {"customer_id": "C1", "month": "2025-11", "purchases": 1, "churned_in_3_months": False},
    {"customer_id": "C2", "month": "2025-11", "purchases": 1, "churned_in_3_months": True},
    {"customer_id": "C3", "month": "2025-11", "purchases": 0, "churned_in_3_months": False},       # no order that month: not in the base
    {"customer_id": "C3", "month": "2025-12", "purchases": 1, "churned_in_3_months": False},
    {"customer_id": "C1", "month": "2025-12", "purchases": 1, "churned_in_3_months": False},
]
TABLES = {"customers": CUSTOMERS, "orders": ORDERS, "order_lines": LINES, "product_states": STATES, "inventory": INVENTORY, "customer_months": MONTHS}


def fake_query(tables=TABLES, page_cap=None, capped_table=None):
    """`query(op, body)` as aito-agent-frame's client: `_search` with from, select, limit, offset; `page_cap` makes the engine return fewer hits."""
    asked = []

    def query(op, body):
        asked.append((op, body))
        assert op == "_search", op
        rows = tables[body["from"]]
        page = rows[body.get("offset", 0): body.get("offset", 0) + body["limit"]]
        if page_cap is not None and (capped_table is None or body["from"] == capped_table):
            page = page[:page_cap]
        return {"total": len(rows), "hits": [{k: r[k] for k in body.get("select", r.keys()) if k in r} for r in page]}
    query.asked = asked
    return query


def test_kpis_lists_the_fixed_choices_with_segment_values_from_the_data():
    out = ka.kpis(fake_query())
    assert out["kpis"] == ["revenue", "margin", "orders", "aov", "churn"]
    assert out["segments"] == {"channel": ["email", "paid_search"], "pets": ["cat", "dog"]}
    with_none = ka.kpis(fake_query({**TABLES, "customers": [*CUSTOMERS, {"customer_id": "C4", "first_source": "email", "pets": None}]}))
    assert with_none["segments"]["pets"] == ["cat", "dog", "no declared pets"]      # a household with no declared pets is a value, not left out


def test_series_revenue_orders_aov_are_counted_from_orders():
    q = fake_query()
    assert ka.kpi_series(q, "revenue")["points"] == [{"month": "2025-11", "value": 80.0}, {"month": "2025-12", "value": 60.0}]
    assert ka.kpi_series(q, "orders")["points"] == [{"month": "2025-11", "value": 2}, {"month": "2025-12", "value": 2}]
    assert ka.kpi_series(q, "aov")["points"] == [{"month": "2025-11", "value": 40.0}, {"month": "2025-12", "value": 30.0}]
    assert ka.kpi_series(q, "revenue")["kind"] == "counted"


def test_series_margin_is_the_gross_profit_of_kept_lines():
    # 2025-11: O1 A 2×(10−4)=12; O2 B 1×(50−30)=20; the returned A does not count → 32. 2025-12: O3 A 1×(9−4)=5; O4 B 2×(20−30)=−20 → −15
    assert ka.kpi_series(fake_query(), "margin")["points"] == [{"month": "2025-11", "value": 32.0}, {"month": "2025-12", "value": -15.0}]


def test_series_churn_is_the_share_of_the_months_buyers_who_ordered_nothing_in_the_next_three_months_only_where_known():
    out = ka.kpi_series(fake_query(), "churn")
    # 2025-11: C1, C2 bought; C2 churned → 0.5 (n 2). 2025-12: C3, C1 bought, none churned → 0.0 (n 2). Both before LABEL_KNOWN_UNTIL (2026-01)
    assert out["points"] == [{"month": "2025-11", "value": 0.5, "n": 2}, {"month": "2025-12", "value": 0.0, "n": 2}]
    tables = {**TABLES, "customer_months": [*MONTHS, {"customer_id": "C1", "month": "2026-02", "purchases": 1, "churned_in_3_months": False}]}
    assert all(p["month"] <= "2026-01" for p in ka.kpi_series(fake_query(tables), "churn")["points"])   # a month whose follow-up is not known is left out


def test_a_segment_filters_by_the_customer():
    q = fake_query()
    assert ka.kpi_series(q, "revenue", {"channel": "paid_search"})["points"] == [{"month": "2025-11", "value": 30.0}, {"month": "2025-12", "value": 60.0}]
    assert ka.kpi_series(q, "orders", {"pets": "dog"})["points"] == [{"month": "2025-11", "value": 1}, {"month": "2025-12", "value": 1}]


def test_a_wrong_kpi_or_segment_is_refused_with_the_choices():
    q = fake_query()
    with pytest.raises(ka.KpiChoiceError, match="revenue, margin, orders, aov, churn"):
        ka.kpi_series(q, "profit")
    with pytest.raises(ka.KpiChoiceError, match="channel, pets"):
        ka.kpi_series(q, "revenue", {"region": "helsinki"})
    with pytest.raises(ka.KpiChoiceError, match="email, paid_search"):
        ka.kpi_series(q, "revenue", {"channel": "tv"})


def test_reads_are_paged_and_a_read_cut_short_raises():
    tables = {**TABLES, "orders": [{**ORDERS[0], "order_id": f"O{i}"} for i in range(7)]}
    ka.kpi_series(fake_query(tables), "orders", page=3)                     # 7 rows in pages of 3
    with pytest.raises(ka.KpiReadError, match="only 2 of 7 orders"):
        ka.kpi_series(fake_query(tables, page_cap=2, capped_table="orders"), "orders", page=3)   # fewer than asked, and the total says more


# ── the same numbers as the views it reuses, on the generated fixtures ──

def _file_query():
    import json
    from pathlib import Path
    data = Path(__file__).resolve().parent.parent / "data"
    tables = {}
    for name in ("customers", "orders", "order_lines", "product_states", "inventory", "customer_months"):
        path = data / f"{name}.json"
        if not path.exists():
            pytest.skip(f"{path.name} missing: run ./do generate-fixtures")
        tables[name] = json.loads(path.read_text())
    return fake_query(tables)


def test_revenue_and_orders_equal_the_overviews_own_counting_on_the_fixtures():
    from src.overview_service import shop_totals
    q = _file_query()
    monthly, _ = shop_totals(ka.read_rows(q, "orders", ["order_id", "customer_id", "month", "total_eur"]))
    assert [{"month": m.month, "value": m.revenue_eur} for m in monthly] == ka.kpi_series(q, "revenue")["points"]
    assert [{"month": m.month, "value": m.orders} for m in monthly] == ka.kpi_series(q, "orders")["points"]


def test_on_the_fixtures_every_segment_value_partitions_revenue():
    q = _file_query()
    whole = {p["month"]: p["value"] for p in ka.kpi_series(q, "revenue")["points"]}
    for name, values in ka.kpis(q)["segments"].items():
        parts: dict = {}
        for v in values:
            for p in ka.kpi_series(q, "revenue", {name: v})["points"]:
                parts[p["month"]] = parts.get(p["month"], 0.0) + p["value"]
        missing = {m: round(whole[m] - parts.get(m, 0.0), 2) for m in whole if abs(whole[m] - parts.get(m, 0.0)) > 0.05}
        assert not missing, f"{name}: revenue of customers with no {name} value, by month: {missing}"


def test_the_canned_fixture_matches_the_module():
    """tests/fixtures/kpi_answers_canned.json is what aito-agent-frame's offline test feeds in: if the module's answers change, this fails until the
    fixture is regenerated, so the tool's test cannot drift from the code."""
    import json
    from pathlib import Path
    canned = json.loads((Path(__file__).parent / "fixtures" / "kpi_answers_canned.json").read_text())
    q = fake_query(canned["tables"])
    assert ka.kpis(q) == canned["expected"]["kpis"]
    for k in ka.KPIS:
        assert ka.kpi_series(q, k) == canned["expected"][f"kpi_series:{k}"]
    assert ka.kpi_series(q, "revenue", {"channel": "paid_search"}) == canned["expected"]["kpi_series:revenue:channel=paid_search"]

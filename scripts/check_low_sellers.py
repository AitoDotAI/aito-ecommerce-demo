#!/usr/bin/env python3
"""The checks of misplaced-promotions-prereg.md amendment 2 (M2-a, M2-b, M3-a, M3-b, M1-c), pooled over seeds.

    python -m scripts.check_low_sellers --seed-dirs <planted>,<m2off>,<m3off> [...] [--json out.json]

Each --seed-dirs names one seed's three generations: everything on, M2 off, M3 off. Reads monthly_sales, product_states,
products and the planted generation's answer keys. Pure: no engine, no network.
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

MIN_PARTS = 3
BASELINE_MONTHS = 12
LAST_MONTHS = 8


def _read(d: Path, name: str):
    return json.loads((d / f"{name}.json").read_text(encoding="utf-8"))


def units_by(d: Path) -> dict[tuple[str, str], int]:
    return {(r["product_sku"], r["month"]): r["units_sold"] for r in _read(d, "monthly_sales")}


def months_before(month: str, n: int) -> list[str]:
    y, m = (int(x) for x in month.split("-"))
    out = []
    for i in range(1, n + 1):
        k = y * 12 + (m - 1) - i
        out.append(f"{k // 12:04d}-{k % 12 + 1:02d}")
    return out


def pooled_share_parts(states: list[dict], units: dict, skus_on_offer=None):
    """(Σ units on offer, Σ shop units, Σ baseline units, Σ baseline shop units) over the last 8 months, Margin watch's baseline.
    `skus_on_offer`: the SKUs whose OFFER months count; None: every FULL-PRICE product-month (the controls)."""
    shop = defaultdict(int)
    for (_, month), n in units.items():
        shop[month] += n
    state = {(s["product_sku"], s["month"]): s for s in states}
    months = sorted({s["month"] for s in states})[-LAST_MONTHS:]
    a = b = c = e = 0
    for (sku, month), s in state.items():
        if month not in months:
            continue
        if skus_on_offer is None:
            if s["on_offer"]:
                continue
        elif not (s["on_offer"] and sku in skus_on_offer):
            continue
        full = [m for m in months_before(month, BASELINE_MONTHS) if (sku, m) in state and not state[(sku, m)]["on_offer"] and shop[m] > 0]
        if not full or shop[month] == 0:
            continue
        a += units.get((sku, month), 0); b += shop[month]
        c += sum(units.get((sku, m), 0) for m in full); e += sum(shop[m] for m in full)
    return a, b, c, e


def seed_values(planted: Path, m2off: Path, m3off: Path) -> dict:
    low = _read(planted, "answer_key/low_sellers")
    overpriced = {r["sku"] for r in low if r["kind"] == "overpriced"}
    dead = {r["sku"] for r in low if r["kind"] == "dead"}
    misplaced = {r["sku"] for r in _read(planted, "answer_key/misplaced_promotions")}
    up, u2, u3 = units_by(planted), units_by(m2off), units_by(m3off)
    states = _read(planted, "product_states")
    dead_offer = {(s["product_sku"], s["month"]) for s in states if s["product_sku"] in dead and s["on_offer"]}
    products = _read(planted, "products")
    first = min(s["month"] for s in states)
    list_first = {s["product_sku"]: s["list_price_eur"] for s in states if s["month"] == first}
    by_cat = defaultdict(list)
    for p in products:
        if p["sku"] in list_first:
            by_cat[p["category"]].append(list_first[p["sku"]])
    cat_of = {p["sku"]: p["category"] for p in products}
    return {
        "m2": (sum(n for (s, _), n in up.items() if s in overpriced), sum(n for (s, _), n in u2.items() if s in overpriced)),
        "m2b": [list_first[s] / statistics.median(by_cat[cat_of[s]]) for s in sorted(overpriced) if s in list_first],
        "m2b_missing": sorted(s for s in overpriced if s not in list_first),
        "m3": (sum(n for (s, _), n in up.items() if s in dead), sum(n for (s, _), n in u3.items() if s in dead)),
        "m3b": (sum(up.get(k, 0) for k in dead_offer), sum(u3.get(k, 0) for k in dead_offer)),
        "m1c_mis": pooled_share_parts(states, up, misplaced),
        "m1c_ctl": pooled_share_parts(states, up, None),
    }


def ratio(parts) -> float | None:
    a, b, c, e = parts
    return (a / b) / (c / e) if b and c and e else None


def judge(per_seed: list[dict]) -> dict:
    tot = lambda key: tuple(map(sum, zip(*(v[key] for v in per_seed))))
    m2, m3, m3b = tot("m2"), tot("m3"), tot("m3b")
    m2b = [x for v in per_seed for x in v["m2b"]]
    mis, ctl = ratio(tot("m1c_mis")), ratio(tot("m1c_ctl"))
    out = {
        "M2-a": {"value": m2[0] / m2[1] if m2[1] else None, "units": m2, "bar": "<= 0.80"},
        "M2-b": {"value": min(m2b) if m2b else None, "n": len(m2b), "missing": [m for v in per_seed for m in v["m2b_missing"]], "bar": ">= 1.30 for all"},
        "M3-a": {"value": m3[0] / m3[1] if m3[1] else None, "units": m3, "bar": "<= 0.25"},
        "M3-b": {"value": m3b[0] / m3b[1] if m3b[1] else None, "units": m3b, "bar": "<= 0.25"},
        "M1-c": {"value": mis / ctl if mis and ctl else None, "misplaced": mis, "controls": ctl, "misplaced_units": tot("m1c_mis")[0], "bar": "within [0.9, 1.1]"},
    }
    passes = {"M2-a": lambda x: x <= 0.80, "M2-b": lambda x: x >= 1.30, "M3-a": lambda x: x <= 0.25, "M3-b": lambda x: x <= 0.25, "M1-c": lambda x: 0.9 <= x <= 1.1}
    for k, v in out.items():
        v["pass"] = None if v["value"] is None else bool(passes[k](v["value"]))
    if out["M2-b"]["missing"]:
        out["M2-b"]["pass"] = False
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed-dirs", action="append", required=True)
    ap.add_argument("--json")
    args = ap.parse_args()
    per_seed = []
    for triple in args.seed_dirs:
        parts = [Path(x) for x in triple.split(",")]
        assert len(parts) == MIN_PARTS, f"--seed-dirs needs planted,m2off,m3off: {triple}"
        per_seed.append(seed_values(*parts))
    out = judge(per_seed)
    for k, v in out.items():
        print(f"{k}: {v['value']:.3f} (bar {v['bar']}) {'NOT JUDGED' if v['pass'] is None else 'PASS' if v['pass'] else 'FAIL'}" if v["value"] is not None else f"{k}: NOT JUDGED")
    if args.json:
        Path(args.json).write_text(json.dumps({"seeds": len(per_seed), **out}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

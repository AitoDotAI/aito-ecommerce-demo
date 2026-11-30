"""The amendment-2 judge's arithmetic (scripts/check_low_sellers.py) on a hand-made shop."""

from scripts import check_low_sellers as c


def _state(sku, month, on_offer):
    return {"product_sku": sku, "month": month, "on_offer": on_offer, "list_price_eur": 10.0}


def test_pooled_share_parts_use_full_price_baseline_months_only():
    states = [_state("A", "2026-01", False), _state("A", "2026-02", True), _state("B", "2026-01", False), _state("B", "2026-02", False)]
    units = {("A", "2026-01"): 10, ("A", "2026-02"): 30, ("B", "2026-01"): 90, ("B", "2026-02"): 70}
    # A on offer in Feb: 30 of 100 against 10 of 100 in its full-price Jan
    assert c.pooled_share_parts(states, units, {"A"}) == (30, 100, 10, 100)
    assert abs(c.ratio((30, 100, 10, 100)) - 3.0) < 1e-12
    # controls: B in Feb (its Jan is the baseline); full-price Jan rows have no baseline month and are skipped
    assert c.pooled_share_parts(states, units, None) == (70, 100, 90, 100)


def test_judge_pools_seeds_and_never_passes_an_empty_check():
    seed = {"m2": (60, 100), "m2b": [1.4, 1.5], "m2b_missing": [], "m3": (10, 100), "m3b": (0, 0),
            "m1c_mis": (30, 100, 30, 100), "m1c_ctl": (50, 100, 50, 100)}
    out = c.judge([seed, seed])
    assert out["M2-a"]["value"] == 0.6 and out["M2-a"]["pass"] is True
    assert out["M2-b"]["pass"] is True and out["M3-a"]["pass"] is True
    assert out["M3-b"]["pass"] is None  # no offer month of a dead product: not judged
    assert out["M1-c"]["value"] == 1.0 and out["M1-c"]["pass"] is True
    assert c.judge([{**seed, "m2b_missing": ["SKU-X"]}])["M2-b"]["pass"] is False

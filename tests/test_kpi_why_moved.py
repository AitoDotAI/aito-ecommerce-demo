"""Why a KPI moved (td-20261222084704024462): the change from the month before, split exactly (to the cent) by each segment field with
aito_why.split_change (one implementation, shared with the accounting demo's /cfo), over the SAME rows the KPI's series sums, so the parts add up
to the series' own change. Counted. AOV and churn are ratios, not sums: said so. Aito's "what is unusual this month" lift needs a month selector
the shared package does not have yet (the orders hold a month, not a date): said so, never a lift from a wrong month.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import kpi_answers as ka
from src.kpi_routes import make_router
from tests.test_kpi_answers import fake_query


def _split(out, by):
    return [(d["value"], d["change"]) for d in out["by"][by]]


def test_revenue_moved_split_by_channel_and_pets_to_the_cent():
    out = ka.why_moved(fake_query(), "revenue", "2025-12")
    assert out["kind"] == "counted" and out["available"] is True
    assert (out["month"], out["previous_month"], out["this_month"], out["previous"], out["change"]) == ("2025-12", "2025-11", 60.0, 80.0, -20.0)
    assert _split(out, "channel") == [("email", -50.0), ("paid_search", 30.0)]
    assert _split(out, "pets") == [("dog", -30.0), ("cat", 10.0)]
    assert out["by"]["channel"][0] == {"value": "email", "this_month": 0.0, "previous_month": 50.0, "change": -50.0}


def test_the_parts_add_up_to_the_series_own_change():
    q = fake_query()
    for kpi in ("revenue", "margin", "orders"):
        points = {p["month"]: p["value"] for p in ka.kpi_series(q, kpi)["points"]}
        out = ka.why_moved(q, kpi, "2025-12")
        assert out["change"] == round(points["2025-12"] - points["2025-11"], 2)
        for by in out["by"]:
            assert round(sum(d["change"] for d in out["by"][by]), 2) == out["change"]


def test_margin_and_orders_split_too():
    m = ka.why_moved(fake_query(), "margin", "2025-12")
    assert m["change"] == -47.0 and _split(m, "channel") == [("paid_search", -27.0), ("email", -20.0)]
    assert _split(m, "pets") == [("cat", -32.0), ("dog", -15.0)]
    o = ka.why_moved(fake_query(), "orders", "2025-12")
    assert o["change"] == 0 and _split(o, "channel") == [("email", -1), ("paid_search", 1)]     # a tie in size: by name


def test_a_segment_is_split_by_the_other_fields_only():
    out = ka.why_moved(fake_query(), "revenue", "2025-12", {"pets": "dog"})
    assert list(out["by"]) == ["channel"] and out["change"] == -30.0
    assert _split(out, "channel") == [("email", -50.0), ("paid_search", 20.0)]


def test_top_keeps_the_largest_moves():
    assert _split(ka.why_moved(fake_query(), "revenue", "2025-12", top=1), "channel") == [("email", -50.0)]


def test_what_is_not_a_sum_and_the_aito_lift_say_so():
    for kpi in ("aov", "churn"):
        out = ka.why_moved(fake_query(), kpi, "2025-12")
        assert out["available"] is False and out["by"] == {} and "not a sum" in out["reason"]
    unusual = ka.why_moved(fake_query(), "revenue", "2025-12")["unusual"]
    assert unusual["available"] is False and "month" in unusual["reason"]


def test_a_month_without_a_month_before_is_refused_with_the_choices():
    with pytest.raises(ka.KpiChoiceError, match="2025-12"):
        ka.why_moved(fake_query(), "revenue", "2025-11")
    with pytest.raises(ka.KpiChoiceError):
        ka.why_moved(fake_query(), "profit", "2025-12")


def test_the_why_moved_route():
    app = FastAPI()
    app.include_router(make_router(lambda: fake_query()))
    c = TestClient(app)
    assert c.get("/api/kpi/v1/why-moved", params={"kpi": "revenue", "month": "2025-12"}).json() == ka.why_moved(fake_query(), "revenue", "2025-12")
    assert c.get("/api/kpi/v1/why-moved", params={"kpi": "revenue", "month": "2025-11"}).status_code == 400
    assert c.post("/api/kpi/v1/why-moved").status_code == 405

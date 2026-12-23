"""The top drivers of a KPI (td-20261222084704024462): for churn, this repo's own churn_drivers (Aito `_relate` of churned customers to profile
fields, plus tenure bands), reused unchanged and given the app's real client. Each driver carries its n and whether it clears the 20-row floor
(aito-why's MIN_ROWS). Drivers by segment, and drivers of revenue, margin, orders or AOV, are not built yet: the answer says so (available: false)
with an empty list, never an invented driver. Those come with "why it moved" (aito-why).
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import kpi_answers as ka
from src.kpi_routes import make_router
from tests.test_kpi_answers import fake_query


def _hit(field, value, lift, f, f_on, f_cond=300, n=1000):
    return {"related": {field: {"$has": value}}, "lift": lift, "fs": {"f": f, "fOnCondition": f_on, "fCondition": f_cond, "n": n}}


class FakeClient:
    """The two calls churn_drivers makes: relate(customers, churned → field) and search(customers, where, limit 0)."""
    RELATE = {
        "pets": [_hit("pets", "aquarium", 1.9, 40, 23), _hit("pets", "dog", 1.02, 500, 153)],
        "region": [_hit("region", "lapland", 0.45, 120, 18), _hit("region", "uusimaa", 1.05, 400, 126)],
        "dog_size": [_hit("dog_size", "large", 1.4, 12, 5)],                      # a driver, but only 12 customers: under the floor
        "diet": [_hit("diet", "grain-free", 1.1, 200, 66)],
    }

    def relate(self, table, where, relate_field, *, limit=20):
        assert table == "customers" and where == {"churned": True}
        return {"hits": self.RELATE[relate_field]}

    def search(self, table, *, where=None, limit=10, **kw):
        assert table == "customers" and limit == 0
        if where is None:
            return {"total": 1000}
        if where == {"churned": True}:
            return {"total": 300}
        band_total = {"under 6": 200, "6–17": 300, "18 or": 500}
        text = str(where)
        churned = "churned" in text
        key = "under 6" if "'$lt': 6}" in text and "$gte" not in text else "18 or" if "'$gte': 18" in text else "6–17"
        return {"total": {"under 6": 90, "6–17": 90, "18 or": 120}[key] if churned else band_total[key]}


def test_churn_drivers_are_churn_drivers_own_top_three_with_n_and_enough():
    out = ka.drivers(FakeClient(), "churn")
    assert out["kind"] == "aito" and out["available"] is True
    assert [(d["field"], d["value"]) for d in out["drivers"]] == [("pets", "aquarium"), ("region", "lapland"), ("tenure", "under 6 months")]
    first = out["drivers"][0]
    assert first == {"field": "pets", "value": "aquarium", "lift": 1.9, "churn_rate": 0.575, "churn_rate_overall": 0.3, "n": 40, "enough": True}
    assert "_relate" in out["evidence"]


def test_a_driver_under_the_floor_is_marked_not_enough_rather_than_dropped():
    out = ka.drivers(FakeClient(), "churn", top=10)
    large = next(d for d in out["drivers"] if d["value"] == "large")
    assert large["n"] == 12 and large["enough"] is False


def test_other_kpis_and_segments_say_not_available_rather_than_invent_drivers():
    for kpi in ("revenue", "margin", "orders", "aov"):
        out = ka.drivers(FakeClient(), kpi)
        assert out["available"] is False and out["drivers"] == [] and "why it moved" in out["reason"]
    out = ka.drivers(FakeClient(), "churn", {"channel": "email"})
    assert out["available"] is False and out["drivers"] == []
    with pytest.raises(ka.KpiChoiceError):
        ka.drivers(FakeClient(), "profit")


def test_the_drivers_route_answers_what_the_module_answers():
    app = FastAPI()
    app.include_router(make_router(lambda: fake_query(), client_factory=lambda: FakeClient()))
    c = TestClient(app)
    assert c.get("/api/kpi/v1/drivers", params={"kpi": "churn"}).json() == ka.drivers(FakeClient(), "churn")
    assert c.get("/api/kpi/v1/drivers", params={"kpi": "profit"}).status_code == 400
    assert c.post("/api/kpi/v1/drivers").status_code == 405

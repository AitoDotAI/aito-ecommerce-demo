"""The KPI forecast (td-20261222084704024462). Churn: Aito's own per-customer P(no order in the three months after their latest order)
(churn_risk.score_active_customers, reused unchanged), summed into the expected number of leavers with retention_service.risk_summary (reused), and
a 95 % interval from Σp(1−p), stated as assuming customers leave independently. Revenue, margin, orders and AOV: an arithmetic seasonal range that
the accounting lane is adding to aito_why (one implementation); until then they say so (available: false), never an invented forecast.
"""

from __future__ import annotations

import math

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import churn_risk, kpi_answers as ka
from src.kpi_routes import make_router
from tests.test_kpi_answers import fake_query


def _scored(pets, p, i):
    return churn_risk.ScoredCustomer(customer_id=f"C{i}", name="x", pets=pets, dog_size=None, region="uusimaa", last_order_month="2026-04",
                                     tenure_months=10, visits=3, latest_rating=None, risk_p=p, evidence={})


SCORED = [_scored("dog", 0.8, 1), _scored("dog", 0.2, 2), _scored(None, 0.6, 3), _scored("cat", 0.1, 4), _scored(None, 0.3, 5)]


@pytest.fixture(autouse=True)
def _scores(monkeypatch):
    monkeypatch.setattr(churn_risk, "score_active_customers", lambda client: list(SCORED))


def test_churn_forecast_is_aitos_expected_leavers_with_an_interval_and_the_likely_count():
    out = ka.forecast(object(), "churn")
    assert out["kind"] == "aito" and out["available"] is True
    assert out["active_customers"] == 5 and out["expected_to_leave"] == 2.0 and out["likely_to_leave"] == 2   # Σp = 2.0; p >= 0.5: 0.8 and 0.6
    se = math.sqrt(sum(s.risk_p * (1 - s.risk_p) for s in SCORED))
    assert out["interval"] == [round(max(0.0, 2.0 - 1.96 * se), 1), round(min(5.0, 2.0 + 1.96 * se), 1)]
    assert "independently" in out["interval_note"] and out["horizon"] == "the next three months"
    assert out["n"] == 5 and out["enough"] is False                       # under the 20-customer floor: shown, marked thin


def test_a_pets_segment_takes_its_customers_including_no_declared_pets():
    assert ka.forecast(object(), "churn", {"pets": "dog"})["expected_to_leave"] == 1.0
    assert ka.forecast(object(), "churn", {"pets": "no declared pets"})["active_customers"] == 2


def test_what_is_not_built_says_so():
    for kpi in ("revenue", "margin", "orders", "aov"):
        out = ka.forecast(object(), kpi)
        assert out["available"] is False and "seasonal" in out["reason"]
    assert ka.forecast(object(), "churn", {"channel": "email"})["available"] is False
    with pytest.raises(ka.KpiChoiceError):
        ka.forecast(object(), "profit")


def test_the_forecast_route():
    app = FastAPI()
    app.include_router(make_router(lambda: fake_query(), client_factory=lambda: object()))
    c = TestClient(app)
    assert c.get("/api/kpi/v1/forecast", params={"kpi": "churn"}).json() == ka.forecast(object(), "churn")
    assert c.get("/api/kpi/v1/forecast", params={"kpi": "profit"}).status_code == 400

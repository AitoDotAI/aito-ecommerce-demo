"""The top actions of a KPI (td-20261222084704024462). Churn: the Retention page's own choice of customers (the likely leavers, p >= LIKELY, with
the most spend at risk: retention_service.at_risk_shown) and its own ranking of actions per customer (retention_actions.ranked_actions_for, Aito's
_predict of an order after each action against none, net of the action's cost), counted into which action is best for how many of them. Aito's
estimate from the shop's recorded actions, not an experiment's measurement, and labelled so. Other KPIs have no recorded actions: said so.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import cache, churn_risk, retention_actions, retention_service, kpi_answers as ka
from src.kpi_routes import make_router
from src.retention_actions import ActionOption, RankedActions
from tests.test_kpi_answers import fake_query
from tests.test_kpi_forecast import _scored

SCORED = [_scored("dog", 0.9, 1), _scored("dog", 0.7, 2), _scored("cat", 0.6, 3), _scored(None, 0.55, 4), _scored("dog", 0.2, 5)]
SPEND = {"C1": 100.0, "C2": 300.0, "C3": 50.0, "C4": 80.0, "C5": 999.0}


def _opt(label, net, lift):
    return ActionOption(action=label.lower(), label=label, visit_p=0.5, purchase_p=0.3 + lift, purchase_lift_p=lift, net_vs_none_eur=net, cost_eur=1.0)


BEST = {"C1": [("Email", 4.0, 0.08), ("No action", 0.0, 0.0)],
        "C2": [("Email", 6.0, 0.1), ("€5 voucher", 2.0, 0.05), ("No action", 0.0, 0.0)],
        "C3": [("No action", 0.0, 0.0), ("Email", -0.4, 0.0)],
        "C4": [("€5 voucher", 3.0, 0.07), ("No action", 0.0, 0.0)]}
ASKED: list[list[str]] = []


def _ranked(client, ids):
    ASKED.append(list(ids))
    return {i: RankedActions(context={}, order_value_eur=40.0, options=[_opt(*o) for o in BEST[i]], best=BEST[i][0][0]) for i in ids}


@pytest.fixture(autouse=True)
def _fakes(monkeypatch):
    ASKED.clear()
    cache.clear()                                  # the scores are kept once per release (ka._active_scores): each test fakes its own
    monkeypatch.setattr(churn_risk, "score_active_customers", lambda client: list(SCORED))
    monkeypatch.setattr(retention_service, "spend_last_12_months", lambda client, ids: {i: SPEND[i] for i in ids})
    monkeypatch.setattr(retention_actions, "ranked_actions_for", _ranked)
    yield
    cache.clear()


def test_churn_actions_count_the_retention_pages_best_action_per_likely_leaver():
    out = ka.actions(object(), "churn")
    assert out["kind"] == "aito" and out["available"] is True
    assert ASKED == [["C2", "C1", "C4", "C3"]]                     # the likely leavers by p × spend; C5 (p 0.2) is not one
    assert out["actions"] == [
        {"label": "Email", "best_for": 2, "net_vs_none_eur": 10.0, "mean_purchase_lift_p": 0.09},
        {"label": "€5 voucher", "best_for": 1, "net_vs_none_eur": 3.0, "mean_purchase_lift_p": 0.07},
        {"label": "No action", "best_for": 1, "net_vs_none_eur": 0.0, "mean_purchase_lift_p": 0.0},
    ]
    assert out["customers_ranked"] == 4 and out["likely_to_leave"] == 4 and out["n"] == 4 and out["enough"] is False
    assert "not an experiment" in out["evidence"]


def test_a_pets_segment_ranks_its_own_likely_leavers():
    out = ka.actions(object(), "churn", {"pets": "dog"})
    assert ASKED == [["C2", "C1"]] and out["actions"][0] == {"label": "Email", "best_for": 2, "net_vs_none_eur": 10.0, "mean_purchase_lift_p": 0.09}
    assert ka.actions(object(), "churn", {"pets": "no declared pets"})["customers_ranked"] == 1


def test_no_likely_leaver_is_an_answer_not_an_error():
    out = ka.actions(object(), "churn", {"pets": "hamster"})
    assert out["available"] is True and out["actions"] == [] and out["customers_ranked"] == 0 and ASKED == []


def test_what_has_no_recorded_actions_says_so():
    for kpi in ("revenue", "margin", "orders", "aov"):
        out = ka.actions(object(), kpi)
        assert out["available"] is False and out["actions"] == [] and "no action" in out["reason"].lower()
    assert ka.actions(object(), "churn", {"channel": "email"})["available"] is False
    with pytest.raises(ka.KpiChoiceError):
        ka.actions(object(), "profit")


def test_the_actions_route():
    app = FastAPI()
    app.include_router(make_router(lambda: fake_query(), client_factory=lambda: object()))
    c = TestClient(app)
    assert c.get("/api/kpi/v1/actions", params={"kpi": "churn"}).json() == ka.actions(object(), "churn")
    assert c.get("/api/kpi/v1/actions", params={"kpi": "profit"}).status_code == 400
    assert c.post("/api/kpi/v1/actions").status_code == 405

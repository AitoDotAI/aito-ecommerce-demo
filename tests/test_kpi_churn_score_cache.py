"""The churn panel scores the active customers ONCE per data release (td-20261224134954634400).

The forecast and the actions both need every active customer's churn score (2,034 `_predict`s in ~21 batches on the generated shop); measured
24.12 on a cold engine, the two scoring at once made the churn panel 11-34 s. Scored once and kept like the analytics sections (src/cache, scoped
to the backend's namespace; the release gate drops the memory layer when the data changes), the second block reads the first one's scores. The
answers must be the same as uncached, also when the scores come back from the persistent layer as JSON."""

from __future__ import annotations

import json

import pytest

from src import cache, churn_risk, kpi_answers as ka, retention_actions, retention_service
from tests import test_kpi_actions as acts

CALLS: list[object] = []


@pytest.fixture(autouse=True)
def _counted(monkeypatch):
    cache.clear()
    CALLS.clear()
    monkeypatch.setattr(churn_risk, "score_active_customers", lambda client: CALLS.append(client) or list(acts.SCORED))
    monkeypatch.setattr(retention_service, "spend_last_12_months", lambda client, ids: {i: acts.SPEND[i] for i in ids})
    monkeypatch.setattr(retention_actions, "ranked_actions_for", acts._ranked)
    yield
    cache.clear()


def test_the_forecast_and_the_actions_score_the_customers_once():
    client = object()
    ka.forecast(client, "churn")
    ka.actions(client, "churn")
    ka.forecast(client, "churn", segment={"pets": "dog"})
    ka.actions(client, "churn", segment={"pets": "dog"})
    assert len(CALLS) == 1


def test_cached_answers_equal_uncached_ones():
    client = object()
    first = (ka.forecast(client, "churn"), ka.actions(client, "churn"), ka.actions(client, "churn", segment={"pets": "dog"}))
    again = (ka.forecast(client, "churn"), ka.actions(client, "churn"), ka.actions(client, "churn", segment={"pets": "dog"}))
    assert len(CALLS) == 1
    assert json.dumps(again, sort_keys=True) == json.dumps(first, sort_keys=True)


def test_scores_read_back_from_the_persistent_layer_give_the_same_answers(monkeypatch):
    client = object()
    uncached = (ka.forecast(client, "churn"), ka.actions(client, "churn"))
    stored = {}
    real_get, real_set = cache.get, cache.set

    def json_set(key, value, ttl=cache.DEFAULT_TTL):
        stored[key] = json.loads(json.dumps(value))           # what `_persist` writes and `get` decodes
        real_set(key, value, ttl)

    cache.clear()
    monkeypatch.setattr(cache, "set", json_set)
    ka.forecast(client, "churn")                              # scores and stores
    cache.clear()                                             # a restarted process: memory empty, the Aito row remains
    monkeypatch.setattr(cache, "get", lambda key: stored.get(key) if key in stored else real_get(key))
    calls = len(CALLS)
    assert (ka.forecast(client, "churn"), ka.actions(client, "churn")) == uncached
    assert len(CALLS) == calls                                # nothing scored again


def test_the_scores_are_kept_per_label_month():
    # a release that moves the latest known month is new data: its key is new even before the gate drops the memory layer
    key = ka.churn_scores_key()
    assert churn_risk.LATEST_MONTH in key and key.startswith("kpi:churn-scores:")

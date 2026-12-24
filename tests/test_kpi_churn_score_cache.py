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


def test_the_scores_are_kept_per_label_month_and_per_release():
    # the persistent layer outlives the memory one (the gate drops only memory on a new release): a key without the release would let the
    # warm-up after a release read the previous release's scores back from Aito
    from src.release_file import Release
    key = ka.churn_scores_key()
    assert churn_risk.LATEST_MONTH in key and key.startswith("kpi:churn-scores:")
    a = ka.churn_scores_key(Release(env="r1", counts={"customers": 3000}))
    b = ka.churn_scores_key(Release(env="r1", counts={"customers": 3001}))
    assert a != b and a == ka.churn_scores_key(Release(env="r1", counts={"customers": 3000}))


# ── the warm-up (src/cache_warmup.warm_all, run in a background thread when the release gate turns ready) ──

class _Up:
    def check_connectivity(self):
        return True


@pytest.fixture
def _quiet_warmup(monkeypatch):
    from src import cache_warmup
    for name in ("get_for_you", "smart_search", "get_filling", "get_review_triage"):
        monkeypatch.setattr(cache_warmup, name, lambda *a, **k: None)
    monkeypatch.setattr(cache_warmup.analytics_sections, "warm", lambda *a, **k: None)
    return cache_warmup


def test_after_the_warm_up_the_first_visitor_scores_nothing(_quiet_warmup):
    client = _Up()
    _quiet_warmup.warm_all(client, verbose=False)
    assert len(CALLS) == 1
    ka.forecast(client, "churn")
    ka.actions(client, "churn")
    assert len(CALLS) == 1


def test_warmed_answers_equal_unwarmed_ones(_quiet_warmup):
    client = _Up()
    unwarmed = (ka.forecast(client, "churn"), ka.actions(client, "churn"))
    cache.clear()
    _quiet_warmup.warm_all(client, verbose=False)
    assert (ka.forecast(client, "churn"), ka.actions(client, "churn")) == unwarmed


def test_a_failed_warm_up_is_logged_and_the_first_visitor_scores_as_before(_quiet_warmup, monkeypatch, caplog):
    import logging
    from src.aito_client import AitoError
    client = _Up()

    def broken(client):
        raise AitoError("engine down")
    monkeypatch.setattr(churn_risk, "score_active_customers", broken)
    with caplog.at_level(logging.WARNING):
        _quiet_warmup.warm_all(client, verbose=False)          # does not raise, and is logged even when not verbose
    assert any("churn scores" in r.getMessage() and "engine down" in r.getMessage() and r.levelno == logging.WARNING for r in caplog.records)
    monkeypatch.setattr(churn_risk, "score_active_customers", lambda client: CALLS.append(client) or list(acts.SCORED))
    out = ka.forecast(client, "churn")
    assert out["available"] and len(CALLS) == 1                # nothing was cached by the failed warm-up


# ── a hung warm-up never hangs a visitor (CPO 24.12): the request waits for the in-flight scoring at most CHURN_SCORES_WAIT_S, then scores ──

def test_a_request_during_a_hung_warm_up_still_answers(monkeypatch):
    import threading
    import time

    release_warmup = threading.Event()
    started = threading.Event()

    def hung_then_fine(client):
        if not started.is_set():                       # the warm-up's call: it hangs until the test lets it go
            started.set()
            release_warmup.wait(10)
        CALLS.append(client)
        return list(acts.SCORED)

    monkeypatch.setattr(churn_risk, "score_active_customers", hung_then_fine)
    monkeypatch.setattr(ka, "CHURN_SCORES_WAIT_S", 0.2)
    client = object()
    warmup = threading.Thread(target=ka.warm_churn_scores, args=(client,), daemon=True)
    warmup.start()
    assert started.wait(5)
    t0 = time.perf_counter()
    out = ka.forecast(client, "churn")
    took = time.perf_counter() - t0
    release_warmup.set()
    warmup.join(5)
    assert out["available"] and out["active_customers"] == len(acts.SCORED)
    assert took < 2, f"the visitor waited {took:.1f} s on a hung warm-up"


def test_a_request_during_a_quick_warm_up_waits_for_it_instead_of_scoring_again(monkeypatch):
    import threading

    go = threading.Event()
    started = threading.Event()

    def slowish(client):
        started.set()
        go.wait(5)
        CALLS.append(client)
        return list(acts.SCORED)

    monkeypatch.setattr(churn_risk, "score_active_customers", slowish)
    client = object()
    warmup = threading.Thread(target=ka.warm_churn_scores, args=(client,), daemon=True)
    warmup.start()
    assert started.wait(5)
    threading.Timer(0.1, go.set).start()
    ka.forecast(client, "churn")
    warmup.join(5)
    assert len(CALLS) == 1


def test_get_or_compute_without_a_wait_bound_is_unchanged():
    import inspect
    assert inspect.signature(cache.get_or_compute).parameters["wait_s"].default is None


# ── the actions answer: the 20 shown customers' rankings (2-3 s, the panel's floor after the score cache), kept the same way ──

def test_the_actions_answer_is_ranked_once_per_segment_and_release():
    client = object()
    acts.ASKED.clear()
    first = ka.actions(client, "churn")
    again = ka.actions(client, "churn")
    assert len(acts.ASKED) == 1 and again == first
    ka.actions(client, "churn", segment={"pets": "dog"})
    ka.actions(client, "churn", top=1)
    assert len(acts.ASKED) == 3                                # another segment or another top is another answer


def test_a_cached_actions_answer_read_back_as_json_is_the_same(monkeypatch):
    client = object()
    uncached = ka.actions(client, "churn")
    stored = {}
    real_set = cache.set
    cache.clear()

    def json_set(key, value, ttl=cache.DEFAULT_TTL):
        stored[key] = json.loads(json.dumps(value))
        real_set(key, value, ttl)
    monkeypatch.setattr(cache, "set", json_set)
    ka.actions(client, "churn")
    cache.clear()
    monkeypatch.setattr(cache, "get", lambda key: stored.get(key))
    acts.ASKED.clear()
    assert ka.actions(client, "churn") == uncached and acts.ASKED == []


def test_the_warm_up_also_ranks_the_whole_shops_actions(_quiet_warmup):
    client = _Up()
    _quiet_warmup.warm_all(client, verbose=False)
    acts.ASKED.clear()
    calls = len(CALLS)
    ka.forecast(client, "churn")
    ka.actions(client, "churn")
    assert acts.ASKED == [] and len(CALLS) == calls


def test_actions_keys_carry_the_release_the_segment_and_top():
    from src.release_file import Release
    r1, r2 = Release(env="r", counts={"customers": 1}), Release(env="r", counts={"customers": 2})
    assert ka.churn_actions_key(None, 3, r1) != ka.churn_actions_key(None, 3, r2)
    assert ka.churn_actions_key("dog", 3, r1) != ka.churn_actions_key(None, 3, r1) != ka.churn_actions_key(None, 1, r1)

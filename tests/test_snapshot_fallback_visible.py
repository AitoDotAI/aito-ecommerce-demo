"""A saved snapshot served because live Aito failed is VISIBLE (td-20261222142227862764; silent-fallback audit, CPO 22.12.2026).

ADR 0024's read order falls back from Aito to the committed JSON snapshot. That stays: it is fair resilience for a demo. But when it happens because
Aito ERRED, the view says so ("showing a saved snapshot from <date>; live Aito is unavailable"), the event is logged once per streak of failures, it is
counted on /api/health, and the fallback is not pinned in L1 (the next request asks Aito again, so a blip does not serve the old snapshot until restart).
A fresh Aito that simply holds no snapshot yet is the other, intended case: the committed JSON serves with no notice, as before.
"""

from __future__ import annotations

import json
import logging

import pytest

from src import precompute_store as store
from src import timing
from src.aito_client import AitoError


class FlakyAito:
    """`_search` raises while `down` is True; otherwise answers `hits`."""

    def __init__(self, hits=None):
        self.down = True
        self.hits = hits or []
        self.searches = 0

    def search(self, table, *, where=None, limit=10):
        self.searches += 1
        if self.down:
            raise AitoError("Aito returned 503 for POST /_search", status_code=503)
        return {"hits": self.hits}


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    store._l1.clear()
    saved = store._aito
    monkeypatch.setattr(store, "_FALLBACK_DIR", tmp_path)
    store.set_namespace("v1@master")
    store.reset_fallback_stats()
    timing.start_request()
    yield
    store._l1.clear()
    store.set_namespace(None)
    store.read_release_snapshots(None)
    store._aito = saved
    store.reset_fallback_stats()


def _bootstrap(tmp_path, name, wrapper):
    d = tmp_path / "v1-master"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps(wrapper))


def test_aito_failing_serves_the_saved_snapshot_with_a_notice_naming_its_date(tmp_path):
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": [], "saved_at": "2026-12-01"})
    store._aito = FlakyAito()
    out = store.serve("demand", lambda: pytest.fail("must not compute live"))
    assert out["rows"] == [1]
    assert out["snapshot_notice"] == {"saved_at": "2026-12-01",
                                      "text": "Showing a saved snapshot from 2026-12-01; live Aito is unavailable."}


def test_a_saved_snapshot_without_a_date_says_so_rather_than_inventing_one(tmp_path):
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    store._aito = FlakyAito()
    assert store.serve("demand", lambda: None)["snapshot_notice"]["text"] == (
        "Showing a saved snapshot (its date was not recorded); live Aito is unavailable.")


def test_the_fallback_is_logged_once_per_streak_and_counted(tmp_path, caplog):
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    aito = FlakyAito(hits=[{"computed_at": 2, "payload": json.dumps({"data": {"rows": [2]}, "timings": []})}])
    store._aito = aito
    with caplog.at_level(logging.WARNING, logger="src.precompute_store"):
        store.serve("demand", lambda: None)
        store.serve("demand", lambda: None)
    warnings = [r for r in caplog.records if "saved snapshot" in r.getMessage()]
    assert len(warnings) == 1 and "demand" in warnings[0].getMessage() and "AitoError" in warnings[0].getMessage()
    assert store.fallback_stats() == {"served": 2, "serving_saved": ["demand"]}


def test_the_fallback_is_not_pinned_the_next_request_asks_aito_again_and_recovers(tmp_path):
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    aito = FlakyAito(hits=[{"computed_at": 2, "payload": json.dumps({"data": {"rows": [2]}, "timings": []})}])
    store._aito = aito
    assert "snapshot_notice" in store.serve("demand", lambda: None)
    store._saved_until.clear()                            # the short reuse (SAVED_RETRY_SECONDS) has passed
    aito.down = False
    out = store.serve("demand", lambda: None)
    assert out == {"rows": [2]}                      # live snapshot, no notice
    assert aito.searches == 2
    assert store.fallback_stats()["serving_saved"] == []


def test_a_fresh_aito_with_no_snapshot_yet_serves_the_committed_json_without_a_notice(tmp_path):
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    aito = FlakyAito()
    aito.down = False                               # reachable, just no row yet: the intended bootstrap case
    store._aito = aito
    assert store.serve("demand", lambda: None) == {"rows": [1]}
    assert store.fallback_stats() == {"served": 0, "serving_saved": []}


def test_the_bootstrap_writer_records_when_the_snapshot_was_saved(tmp_path):
    store.write_bootstrap("demand", {"data": {"rows": [1]}, "timings": []})
    saved = json.loads((tmp_path / "v1-master" / "demand.json").read_text())
    assert isinstance(saved["saved_at"], str) and len(saved["saved_at"]) == 10   # YYYY-MM-DD


def test_health_reports_the_snapshot_fallbacks(app_module, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    store._aito = FlakyAito()
    store.serve("demand", lambda: None)
    monkeypatch.setattr(app_module.aito, "check_connectivity", lambda: False)
    monkeypatch.setattr(app_module.cache, "get", lambda key: None)
    body = TestClient(app_module.app).get("/api/health").json()
    assert body["snapshot_fallbacks"] == {"served": 1, "serving_saved": ["demand"]}


# ── CPO review of #220 ─────────────────────────────────────────────

def test_while_aito_hangs_the_saved_snapshot_is_reused_for_a_short_while_not_asked_for_on_every_request(tmp_path):
    # a hanging Aito costs a request the client timeout (90 s, three reads on /api/overview): the flagged fallback is kept for SAVED_RETRY_SECONDS
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    aito = FlakyAito()
    store._aito = aito
    first = store.serve("demand", lambda: None)
    second = store.serve("demand", lambda: None)
    assert first == second and "snapshot_notice" in second      # still flagged: the notice stays while it is reused
    assert aito.searches == 1
    assert 30 <= store.SAVED_RETRY_SECONDS <= 60


def test_a_corrupt_row_with_aito_up_is_one_streak_not_a_recovery_per_request(tmp_path, caplog):
    import logging
    _bootstrap(tmp_path, "demand", {"data": {"rows": [1]}, "timings": []})
    aito = FlakyAito(hits=[{"computed_at": 2, "payload": "{ not json"}])
    aito.down = False
    store._aito = aito
    with caplog.at_level(logging.INFO, logger="src.precompute_store"):
        store.serve("demand", lambda: None)
        store._saved_until.clear()                            # past the short reuse: the next request asks Aito again
        store.serve("demand", lambda: None)
    msgs = [r.getMessage() for r in caplog.records]
    assert sum("Serving the saved snapshot" in m for m in msgs) == 1
    assert not any("answers for snapshot" in m for m in msgs)  # Aito answered, but the row did not parse: not a recovery


def test_the_overview_headlines_reading_a_view_do_not_count_as_serving_it(tmp_path):
    _bootstrap(tmp_path, "supply", {"data": {"rows": [1]}, "timings": []})
    store._aito = FlakyAito()
    store.get("supply"); store.get("supply"); store.get("supply")   # what owner_headlines does through _view_data
    assert store.fallback_stats()["served"] == 0
    store.serve("supply", lambda: None)
    assert store.fallback_stats()["served"] == 1


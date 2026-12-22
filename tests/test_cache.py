"""Offline tests for the two-layer cache's persistence semantics.

Covers the TTL-honoring read and the upsert write — the two bugs that
let a short-TTL (or pre-reload) entry live forever and let duplicate
rows accumulate per key. Uses a fake Aito client; no live DB.
"""

from __future__ import annotations

import datetime
import json

import pytest

from src import cache


def _iso(offset_seconds: int) -> str:
    """ISO-8601 UTC instant `offset_seconds` from now (negative = past)."""
    return (
        datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(seconds=offset_seconds)
    ).isoformat()


class FakeAitoClient:
    """Records requests; returns a canned `_search` hit if seeded."""

    def __init__(self, search_hit: dict | None = None):
        self.search_hit = search_hit
        self.requests: list[tuple[str, str, dict | None]] = []

    def _request(self, method: str, path: str, json: dict | None = None):
        self.requests.append((method, path, json))
        if path == "/_search":
            return {"hits": [self.search_hit] if self.search_hit else []}
        return {}


@pytest.fixture(autouse=True)
def _isolate_cache():
    """Each test gets a clean module state."""
    cache._cache.clear()
    saved = cache._aito_client
    yield
    cache._cache.clear()
    cache._aito_client = saved


def _row(value, expires_at: str) -> dict:
    return {
        "cache_key": cache._key_hash("k"),
        "endpoint": "smart_search",
        "response_json": json.dumps(value),
        "created_at": _iso(0),
        "expires_at": expires_at,
    }


def test_get_returns_fresh_persisted_entry():
    cache._aito_client = FakeAitoClient(search_hit=_row({"hits": [1, 2]}, _iso(300)))
    assert cache.get("k") == {"hits": [1, 2]}
    # And it back-fills the in-memory layer for the next read — under the
    # namespaced key, since an entry belongs to one backend.
    assert cache._scoped("k") in cache._cache


def test_get_treats_expired_persisted_entry_as_miss():
    # Row exists but expired 60 s ago — must NOT be served. This is the
    # bug that kept stale (and cross-contaminated) entries alive forever.
    cache._aito_client = FakeAitoClient(search_hit=_row({"hits": ["stale"]}, _iso(-60)))
    assert cache.get("k") is None


def test_get_prefers_unexpired_memory_layer():
    import time
    cache._aito_client = FakeAitoClient(search_hit=_row({"v": "aito"}, _iso(300)))
    # Seed L1 directly (no persist thread, so the request count is stable).
    cache._cache[cache._scoped("k")] = (time.monotonic() + 300, {"v": "memory"})
    assert cache.get("k") == {"v": "memory"}
    # Memory hit must short-circuit before any Aito read.
    assert cache._aito_client.requests == []


def test_persist_upserts_delete_then_insert_with_expiry():
    client = FakeAitoClient()
    cache._persist(client, "smart_search:maija:food", {"x": 1}, ttl=300)
    paths = [(m, p) for (m, p, _) in client.requests]
    # Delete-by-key precedes the insert (one row per key, not append).
    assert paths == [("POST", "/data/_delete"), ("POST", "/data/prediction_cache")]
    delete_body = client.requests[0][2]
    assert delete_body == {
        "from": "prediction_cache",
        "where": {"cache_key": cache._key_hash("smart_search:maija:food")},
    }
    insert_body = client.requests[1][2]
    assert insert_body["endpoint"] == "smart_search"
    # expires_at is in the future and after created_at.
    assert insert_body["expires_at"] > insert_body["created_at"]


# ── Namespacing: a cached answer belongs to ONE backend ──────────────


def test_entries_are_scoped_per_api_version_and_env(monkeypatch):
    """The bug this prevents: v1 and v2 answer the same question
    differently, so a key built from the question alone lets one version
    serve the other's result — silently, because both are well-formed.

    Observed before the fix: a v2 run of "For You" returned a flawless
    all-cat list for a cat owner because it replayed v1's cached entry.
    With the cache bypassed, v2 actually returned cat, dog, dog, dog,
    aquarium. A flip to v2 would have looked correct until each TTL
    expired, then degraded.
    """
    cache.clear()
    cache.set_namespace("v1@master")
    cache.set("for_you:maija:12", {"pets": ["cat"] * 5})

    cache.set_namespace("v2@v2")
    assert cache.get("for_you:maija:12") is None, (
        "v2 must not read v1's entry"
    )

    cache.set("for_you:maija:12", {"pets": ["cat", "dog", "dog"]})
    assert cache.get("for_you:maija:12") == {"pets": ["cat", "dog", "dog"]}

    # ...and writing under v2 must not have clobbered v1's answer.
    cache.set_namespace("v1@master")
    assert cache.get("for_you:maija:12") == {"pets": ["cat"] * 5}
    cache.set_namespace(None)
    cache.clear()


def test_lazy_namespace_matches_the_config_property(monkeypatch):
    """`cache` derives the namespace from the environment when startup
    has not set one (PUBLIC_DEMO / memory-only / tests). That duplicates
    `Config.api_namespace`, so pin them together — if they drift, cache
    entries silently land in the wrong namespace."""
    from src.config import Config

    cache.set_namespace(None)
    cfg_kwargs = dict(aito_api_url="https://x", aito_api_key="k", public_demo=False)

    monkeypatch.delenv("AITO_USE_V2", raising=False)
    monkeypatch.delenv("AITO_ENV", raising=False)
    assert cache._current_namespace() == Config(**cfg_kwargs).api_namespace

    monkeypatch.setenv("AITO_USE_V2", "1")
    expected = Config(**cfg_kwargs, use_v2=True, aito_env="master").api_namespace
    assert cache._current_namespace() == expected

    monkeypatch.setenv("AITO_ENV", "pr-42")
    expected = Config(**cfg_kwargs, use_v2=True, aito_env="pr-42").api_namespace
    assert cache._current_namespace() == expected


# ── td-20261222142227862764: a failing Aito layer is logged once per streak and counted, the miss stays a miss ──

class FailingAito:
    """`_search` and the writes raise AitoError (or `_search` answers with no hits list) while `down` is set."""

    def __init__(self, malformed: bool = False):
        self.down = True
        self.malformed = malformed

    def _request(self, method, path, json=None):
        from src.aito_client import AitoError
        if self.down:
            if self.malformed and path == "/_search":
                return {"total": 1}
            raise AitoError(f"Aito returned 503 for {method} {path}", status_code=503)
        return {"hits": []} if path == "/_search" else {}


@pytest.fixture
def _fresh_stats():
    cache.reset_aito_failure_stats()
    yield
    cache.reset_aito_failure_stats()


@pytest.mark.parametrize("malformed", [False, True])
def test_a_failing_cache_read_is_a_miss_logged_once_per_streak_and_counted(caplog, _fresh_stats, malformed):
    import logging
    aito = FailingAito(malformed=malformed)
    cache._aito_client = aito
    with caplog.at_level(logging.INFO, logger="src.cache"):
        assert cache.get("k1") is None and cache.get("k2") is None     # still a miss: the caller recomputes
        aito.down = False
        assert cache.get("k3") is None                                  # a real miss: Aito answered
    msgs = [r.getMessage() for r in caplog.records]
    assert sum("cache read from Aito failed" in m for m in msgs) == 1
    assert sum("cache read from Aito works again" in m for m in msgs) == 1
    assert cache.aito_failure_stats()["read_failures"] == 2


def test_a_failing_cache_persist_is_logged_once_per_streak_and_counted(caplog, _fresh_stats):
    import logging
    aito = FailingAito()
    with caplog.at_level(logging.INFO, logger="src.cache"):
        cache._persist(aito, "k1", {"v": 1}, 60)
        cache._persist(aito, "k2", {"v": 2}, 60)
        aito.down = False
        cache._persist(aito, "k3", {"v": 3}, 60)
    msgs = [r.getMessage() for r in caplog.records]
    assert sum("cache persist to Aito failed" in m for m in msgs) == 1
    assert sum("cache persist to Aito works again" in m for m in msgs) == 1
    assert cache.aito_failure_stats()["persist_failures"] == 2


def test_health_reports_the_cache_failures(app_module, monkeypatch, _fresh_stats):
    from fastapi.testclient import TestClient
    cache._aito_client = FailingAito()
    cache.get("k1")
    monkeypatch.setattr(app_module.aito, "check_connectivity", lambda: False)
    body = TestClient(app_module.app).get("/api/health").json()
    assert body["cache_aito_failures"]["read_failures"] >= 1


class CorruptRowAito:
    """Aito is UP, but the cache row it holds does not decode."""

    def _request(self, method, path, json=None):
        return {"hits": [{"expires_at": "not a date", "response_json": "{"}]} if path == "/_search" else {}


def test_a_corrupt_row_is_one_failure_streak_not_a_recovery_per_request(caplog, _fresh_stats):
    # CPO review of #222: the read must count as working only after the row decodes, or a corrupt row would reset the streak on every request
    import logging
    cache._aito_client = CorruptRowAito()
    with caplog.at_level(logging.INFO, logger="src.cache"):
        assert cache.get("k1") is None and cache.get("k2") is None
    msgs = [r.getMessage() for r in caplog.records]
    assert sum("cache read from Aito failed" in m for m in msgs) == 1
    assert not any("read from Aito works again" in m for m in msgs)   # the recovery line, not the warning's "until it works again"


def test_the_health_check_own_cache_read_is_not_counted(_fresh_stats):
    # a pinger hits /api/health, whose own cache.get("health") would add a failure per ping during an outage
    cache._aito_client = FailingAito()
    assert cache.get("health") is None
    assert cache.aito_failure_stats()["read_failures"] == 0


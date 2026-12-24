"""Two-layer cache: in-memory for speed, Aito for persistence.

Layer 1: In-memory dict with TTL — instant reads, cleared on restart.
Layer 2: Aito `prediction_cache` table — survives restarts, analyzable
via `_relate`, and demonstrates Aito as both prediction engine and
prediction store.

On get: check memory → check Aito → miss.
On set: write to memory AND to Aito (background thread).

Single-tenant: one Aito client, one keyspace. Multi-tenant
partitioning was dropped vs. `aito-erp-demo`; restore it from there if
you ever need per-tenant isolation again.

Public-demo mode (`PUBLIC_DEMO=1`): the persistent layer is disabled
entirely. `init_persistent_cache` becomes a no-op so we never try to
PUT a schema with a read-only API key, and the in-memory TTL cache is
the only path. Trade-off: cold cache after every restart; the warmup
loop pays the predict cost again. Acceptable for a public demo where
we'd rather not write to Aito at all.
"""

import datetime
import hashlib
import json
import logging
import os
import time
import threading
from typing import Any

from src.aito_client import AitoClient, AitoError
from src.config import current_api_namespace

logger = logging.getLogger(__name__)

# A failing Aito layer (td-20261222142227862764): a read is still a miss and a persist is still dropped (the value is recomputed), but each kind is
# logged ONCE per streak of failures (INFO when it works again) and counted for /api/health, so a flapping or unreachable Aito leaves a trace.
_failure_mutex = threading.Lock()
_failures = {"read_failures": 0, "persist_failures": 0}
_failing: set[str] = set()


def aito_failure_stats() -> dict:
    with _failure_mutex:
        return {**_failures, "failing_now": sorted(_failing)}


def reset_aito_failure_stats() -> None:
    with _failure_mutex:
        _failures.update(read_failures=0, persist_failures=0)
        _failing.clear()


def _aito_failed(kind: str, exc: Exception) -> None:
    """`kind` is 'read' or 'persist'."""
    with _failure_mutex:
        _failures["read_failures" if kind == "read" else "persist_failures"] += 1
        first = kind not in _failing
        _failing.add(kind)
    if first:
        logger.warning("Persistent cache %s %s Aito failed (%s); %s. Logged once until it works again.", kind,
                       "from" if kind == "read" else "to", type(exc).__name__,
                       "treating it as a miss" if kind == "read" else "the value stays in this process only")


def _aito_works(kind: str) -> None:
    with _failure_mutex:
        was = kind in _failing
        _failing.discard(kind)
    if was:
        logger.info("Persistent cache %s %s Aito works again.", kind, "from" if kind == "read" else "to")

PUBLIC_DEMO = os.environ.get("PUBLIC_DEMO", "").lower() in ("1", "true", "yes")

# ── Layer 1: In-memory TTL cache ──────────────────────────────────

_cache: dict[str, tuple[float, Any]] = {}
DEFAULT_TTL = 600  # 10 minutes

# ── Per-key compute lock ─────────────────────────────────────────
#
# Prevents stampede: when the warmup thread is computing a key and a
# user request asks for the same key, the second caller waits on the
# warmup's result instead of racing it with a parallel Aito call.
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(key: str) -> threading.Lock:
    with _locks_guard:
        lock = _locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _locks[key] = lock
        return lock


# ── Cache namespace: which backend produced the answer ────────────
#
# A cached entry is only valid for the API version + env it came from.
# v1/master and v2/<env> are different engines over different data and
# answer the same question differently, so a key built from the question
# alone lets one version serve the other's results — silently, because
# both answers are well-formed. Observed: a v2 run of "For You" returned
# a flawless all-cat list for a cat owner because it replayed v1's cached
# entry; with the cache bypassed, v2 actually returned cat, dog, dog,
# dog, aquarium.
#
# Scoping here rather than at each call site means every caller is
# covered, including ones added later that forget about v2 entirely.

_namespace: str | None = None


def set_namespace(namespace: str) -> None:
    """Scope every cache entry to a backend. Called at startup."""
    global _namespace
    _namespace = namespace


def _current_namespace() -> str:
    """The active namespace.

    Read from the environment when `set_namespace` has not run (the
    memory-only / PUBLIC_DEMO path, and tests), mirroring
    `Config.api_namespace`. `tests/test_cache.py` pins the two to the
    same value so they cannot drift apart.
    """
    if _namespace is not None:
        return _namespace
    return current_api_namespace()


def _scoped(key: str) -> str:
    return f"{_current_namespace()}|{key}"


def get_or_compute(key: str, compute_fn, ttl: int = DEFAULT_TTL, wait_s: float | None = None) -> Any:
    """Cache-aware compute: return cached value if present, otherwise
    serialise concurrent computations under a per-key lock.

    `wait_s` bounds the wait for a computation already in flight (a
    background warm-up): after it, the caller computes on its own, so a
    hung warm-up never hangs a request. None waits as long as it takes."""
    cached = get(key)
    if cached is not None:
        return cached
    lock = _lock_for(_scoped(key))
    if not lock.acquire(timeout=-1 if wait_s is None else wait_s):
        logger.warning("Waited %.1f s for the in-flight computation of %s; computing it for this request instead.", wait_s, key.split(":", 1)[0])
        value = compute_fn()
        set(key, value, ttl=ttl)
        return value
    try:
        cached = get(key)
        if cached is not None:
            return cached
        value = compute_fn()
        set(key, value, ttl=ttl)
        return value
    finally:
        lock.release()


# ── Layer 2: Aito persistent cache ────────────────────────────────

_aito_client: AitoClient | None = None

CACHE_TABLE = "prediction_cache"
CACHE_SCHEMA = {
    "type": "table",
    "columns": {
        "cache_key": {"type": "String", "nullable": False},
        "endpoint": {"type": "String", "nullable": False},
        "response_json": {"type": "String", "nullable": False},
        "created_at": {"type": "String", "nullable": False},
        # ISO-8601 UTC instant after which the row is stale. `get()`
        # honors this so a reload (`./do reset-data`) or a TTL lapse
        # can't serve outdated predictions indefinitely.
        "expires_at": {"type": "String", "nullable": False},
    },
}


def init_persistent_cache(client: AitoClient) -> None:
    """Register the Aito client and ensure the cache table exists.
    Call once at startup.

    No-op in `PUBLIC_DEMO` mode: registering would trip read-only API
    keys and writing the cache row on `set()` would fail anyway. The
    memory-only TTL cache handles a public demo's traffic shape fine.
    """
    global _aito_client

    # Before the PUBLIC_DEMO return: the memory-only path needs scoping
    # just as much as the persistent one.
    set_namespace(client._config.api_namespace)

    # A read-only client (master while a sandbox is configured, ADR 0043)
    # can't write cache rows, so it gets the memory-only cache too.
    if PUBLIC_DEMO or client.read_only:
        return

    _aito_client = client

    try:
        schema = client.get_schema()
        existing = schema.get("schema", {}).get(CACHE_TABLE)
        if existing is None:
            client._request("PUT", f"/schema/{CACHE_TABLE}", json=CACHE_SCHEMA)
            print(f"  Created {CACHE_TABLE} table.")
        elif "expires_at" not in existing.get("columns", {}):
            # Pre-TTL cache table — recreate with the expiry column.
            # Safe to drop: it's a cache, so this just forces recompute.
            client._request("DELETE", f"/schema/{CACHE_TABLE}")
            client._request("PUT", f"/schema/{CACHE_TABLE}", json=CACHE_SCHEMA)
            print(f"  Migrated {CACHE_TABLE} table (added expires_at).")
    except AitoError as e:
        print(f"  Could not create cache table: {e}")


def _key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16]


# Read by /api/health itself: a pinger during an outage would count one failure per ping, so this key is neither counted nor logged
_UNCOUNTED_KEYS = frozenset({"health"})


def get(key: str) -> Any | None:
    """Check memory first, then Aito."""
    counted = key not in _UNCOUNTED_KEYS
    key = _scoped(key)
    entry = _cache.get(key)
    if entry is not None:
        expires_at, value = entry
        if time.monotonic() <= expires_at:
            return value
        del _cache[key]

    if _aito_client is not None:
        try:
            result = _aito_client._request(
                "POST", "/_search",
                json={
                    "from": CACHE_TABLE,
                    "where": {"cache_key": _key_hash(key)},
                    "limit": 1,
                },
            )
            hits = result.get("hits") if isinstance(result, dict) else None
            if not isinstance(hits, list):
                raise AitoError(f"the {CACHE_TABLE} read has no hits list")
            if not hits:
                if counted:
                    _aito_works("read")       # a real miss: Aito answered
                return None
            if hits:
                row = hits[0]
                expires_at = datetime.datetime.fromisoformat(row["expires_at"])
                now = datetime.datetime.now(datetime.timezone.utc)
                # Honor the stored expiry — a stale persisted row is a
                # miss, not a hit. Without this, entries written under a
                # short TTL (or before a data reload) live forever.
                if expires_at <= now:
                    if counted:
                        _aito_works("read")   # the row decoded: an expired entry is a real miss
                    return None
                value = json.loads(row["response_json"])
                if counted:
                    _aito_works("read")       # only now: a row that does not decode is a failure, not a recovery
                # Re-seed L1 with the *remaining* lifetime, not a fresh
                # DEFAULT_TTL, so both layers agree on when this expires.
                remaining = (expires_at - now).total_seconds()
                _cache[key] = (time.monotonic() + remaining, value)
                return value
        except (AitoError, json.JSONDecodeError, KeyError, ValueError) as exc:
            if counted:
                _aito_failed("read", exc)

    return None


def _persist(client: AitoClient, key: str, value: Any, ttl: int) -> None:
    """Upsert one cache row: drop any prior rows for this key, then
    insert the fresh one. `set()` runs this in a background thread;
    tests call it directly.

    Upsert (not append) keeps the table at one row per key — the old
    `POST /data` accumulated a new row on every write, so `get()`'s
    `limit: 1` returned an arbitrary stale duplicate.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    record = {
        "cache_key": _key_hash(key),
        "endpoint": key.split(":", 1)[0],
        "response_json": json.dumps(value, default=str),
        "created_at": now.isoformat(),
        "expires_at": (now + datetime.timedelta(seconds=ttl)).isoformat(),
    }
    try:
        # Delete-by-query then insert. `/data/_delete` takes {from, where}
        # (Aito DeleteOperation); a no-match delete is a harmless no-op.
        client._request(
            "POST", "/data/_delete",
            json={"from": CACHE_TABLE, "where": {"cache_key": record["cache_key"]}},
        )
        client._request("POST", f"/data/{CACHE_TABLE}", json=record)
        _aito_works("persist")
    except AitoError as exc:
        _aito_failed("persist", exc)


def set(key: str, value: Any, ttl: int = DEFAULT_TTL) -> None:
    """Write to memory and persist to Aito in background."""
    key = _scoped(key)
    _cache[key] = (time.monotonic() + ttl, value)

    if _aito_client is not None:
        client = _aito_client
        threading.Thread(
            target=_persist, args=(client, key, value, ttl), daemon=True
        ).start()


def clear() -> None:
    """Clear in-memory cache only. Aito persistent cache is left intact."""
    _cache.clear()


def clear_all() -> None:
    """Clear in-memory cache + Aito cache table."""
    _cache.clear()
    if _aito_client is not None:
        try:
            _aito_client._request("DELETE", f"/schema/{CACHE_TABLE}")
            _aito_client._request("PUT", f"/schema/{CACHE_TABLE}", json=CACHE_SCHEMA)
            print("Cleared Aito prediction cache.")
        except AitoError as e:
            print(f"Could not clear Aito cache: {e}")

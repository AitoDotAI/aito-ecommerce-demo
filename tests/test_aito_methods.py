"""Offline tests for AitoClient's query methods.

Mocks the HTTP layer with `pytest-httpx` so we can assert the *body
shape* each method emits without needing a live Aito DB. Live
sanity checks live in `./do aito-check` (which lands per view).
"""

from __future__ import annotations

import pytest
from pytest_httpx import HTTPXMock

from src.aito_client import AitoClient, AitoError
from src.config import Config


@pytest.fixture
def client() -> AitoClient:
    """A v1 client, pinned explicitly rather than inheriting the default.

    These assert the bodies the query methods BUILD. On v2 the compat
    layer rewrites some of them on the way out (`relate` to the array
    form, `exclusiveness: false` to `field.$feature`, `$matches` dropped
    from `select`), so running them against v2 would assert the adapted
    shape and quietly stop covering the unadapted one. The v2 side is
    covered by `tests/test_v2_compat.py`.

    Pinning also means the default flipping again cannot silently
    repoint these at another API.
    """
    cfg = Config(
        aito_api_url="https://example.aito.app",
        aito_api_key="test-key",
        public_demo=False,
        use_v2=False,
        aito_env="master",
    )
    return AitoClient(cfg)


def _last_body(httpx_mock: HTTPXMock) -> dict:
    return httpx_mock.get_requests()[-1].read() and __import__("json").loads(
        httpx_mock.get_requests()[-1].read()
    )


def test_predict_emits_canonical_body(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_predict",
        method="POST",
        json={"hits": [{"feature": "large-breed", "$p": 0.92}]},
    )
    client.predict(
        table="products",
        where={"name": "Tundrafield Large Breed Adult"},
        predict_field="dietary",
    )
    body = _last_body(httpx_mock)
    assert body["from"] == "products"
    assert body["where"] == {"name": "Tundrafield Large Breed Adult"}
    assert body["predict"] == "dietary"
    # $why with sentinel-tagged highlights is part of the demo's
    # explainability story — every predict call asks for it.
    select = body["select"]
    assert "$p" in select and "feature" in select
    why_node = next(s for s in select if isinstance(s, dict))
    assert why_node["$why"]["highlight"]["posPreTag"] == "«"


def test_recommend_omits_select_when_unset(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_recommend",
        method="POST",
        json={"hits": []},
    )
    client.recommend(
        table="order_lines",
        where={"orders.customer_id": "CUST-00001"},
        recommend_field="product_sku",
        goal={"returned": False},
    )
    body = _last_body(httpx_mock)
    assert body["recommend"] == "product_sku"
    assert body["goal"] == {"returned": False}
    # Default behaviour: leave select absent so Aito returns every
    # column of the linked products table.
    assert "select" not in body


def test_relate_round_trips_relate_field(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_relate",
        method="POST",
        json={"hits": []},
    )
    client.relate(
        table="order_lines",
        where={"category": "dry-food", "pet_type": "dog"},
        relate_field="category",
    )
    body = _last_body(httpx_mock)
    assert body["relate"] == "category"


def test_search_strips_optional_args(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_search",
        method="POST",
        json={"hits": [], "offset": 0, "total": 0},
    )
    client.search(table="products", limit=5)
    body = _last_body(httpx_mock)
    assert body == {"from": "products", "limit": 5, "offset": 0}


def test_search_passes_where_and_order_by(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_search",
        method="POST",
        json={"hits": []},
    )
    client.search(
        table="products",
        where={"name": "food"},
        order_by="price_eur",
        limit=10,
    )
    body = _last_body(httpx_mock)
    assert body["where"] == {"name": "food"}
    assert body["orderBy"] == "price_eur"


def test_evaluate_wraps_body_in_evaluate_key(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_evaluate",
        method="POST",
        json={"accuracy": 0.72, "baseAccuracy": 0.5, "totalCases": 200},
    )
    client.evaluate(
        table="order_lines",
        where={"category": {"$get": "category"}},
        predict_field="returned",
    )
    body = _last_body(httpx_mock)
    # Which rows to hold out, plus the prediction shape. See ADR 0010.
    assert "evaluate" in body
    assert body["evaluate"]["predict"] == "returned"
    assert body["evaluate"]["where"] == {"category": {"$get": "category"}}


def test_evaluate_holds_out_a_seeded_sample_not_the_first_rows(
    client, httpx_mock: HTTPXMock
):
    """A positional `testSource.limit` takes the HEAD of the table, and
    ordered tables make the head unrepresentative. On this demo's data it
    turned a working pet_type model into "accuracy 0.06, baseline 0.0".
    The hold-out must be a seeded random sample, and nothing positional
    may sneak back in."""
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_evaluate",
        method="POST",
        json={"accuracy": 0.9, "baseAccuracy": 0.4, "n": 200},
    )
    client.evaluate(table="products", where={}, predict_field="pet_type")
    body = _last_body(httpx_mock)
    assert body["test"] == {"$sample": {"n": 200, "seed": 0}}
    assert "testSource" not in body, "a first-N testSource is the bug"


def test_evaluate_body_is_what_evaluate_sends(client, httpx_mock: HTTPXMock):
    """The Evaluation view displays `evaluate_body`; it must be byte-for-
    byte the request, or the panel shows a query that was never run."""
    from src.aito_client import AitoClient

    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_evaluate",
        method="POST",
        json={"accuracy": 0.9, "baseAccuracy": 0.4, "n": 50},
    )
    args = ("products", {"brand": {"$get": "brand"}}, "pet_type")
    client.evaluate(*args, test_n=50, seed=7)
    assert _last_body(httpx_mock) == AitoClient.evaluate_body(*args, test_n=50, seed=7)


def test_estimate_emits_expected_body(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_estimate",
        method="POST",
        json={"estimate": 3.76},
    )
    client.estimate(
        table="monthly_sales",
        where={"product_sku": "SKU-PT-0042", "month": "2026-05"},
        estimate_field="units_sold",
    )
    body = _last_body(httpx_mock)
    assert body["from"] == "monthly_sales"
    assert body["where"] == {"product_sku": "SKU-PT-0042", "month": "2026-05"}
    assert body["estimate"] == "units_sold"
    assert body["select"] == ["estimate", "why"]
    assert "model" not in body   # K-NN is the default


def test_estimate_carries_model_when_set(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_estimate",
        method="POST",
        json={"estimate": 5.0},
    )
    client.estimate(
        table="product_states",
        where={"product_sku": "SKU-PT-0001"},
        estimate_field="price_eur",
        model="regression",
    )
    body = _last_body(httpx_mock)
    assert body["model"] == "regression"


def test_estimate_drops_why_when_unwanted(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_estimate",
        method="POST",
        json={"estimate": 3.76},
    )
    client.estimate(
        table="monthly_sales",
        where={},
        estimate_field="units_sold",
        with_why=False,
    )
    body = _last_body(httpx_mock)
    assert body["select"] == ["estimate"]


def test_aggregate_emits_expected_body(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_aggregate",
        method="POST",
        json={"mean": 5.9, "min": 4.5, "max": 6.6},
    )
    client.aggregate(
        table="product_states",
        where={"product_sku": "SKU-PT-0001"},
        aggregate_fields=["price_eur.$mean", "price_eur.$min"],
    )
    body = _last_body(httpx_mock)
    assert body["from"] == "product_states"
    assert body["where"] == {"product_sku": "SKU-PT-0001"}
    assert body["aggregate"] == ["price_eur.$mean", "price_eur.$min"]


def test_aggregate_omits_where_when_none(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_aggregate",
        method="POST",
        json={"mean": 1.0},
    )
    client.aggregate(
        table="monthly_sales",
        where=None,
        aggregate_fields=["units_sold.$mean"],
    )
    body = _last_body(httpx_mock)
    assert "where" not in body


def test_batch_posts_query_array_and_returns_ordered_results(
    client, httpx_mock: HTTPXMock
):
    # `_batch` takes a JSON *array* of query bodies and returns results
    # in the same order — used to collapse a sequential read fan-out
    # (e.g. per-segment customer counts) into one round-trip.
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_batch",
        method="POST",
        json=[{"total": 1263}, {"total": 894}],
    )
    out = client.batch([
        {"from": "customers", "where": {"segment": "dog_owner"}, "limit": 0},
        {"from": "customers", "where": {"segment": "cat_owner"}, "limit": 0},
    ])
    assert out == [{"total": 1263}, {"total": 894}]
    body = _last_body(httpx_mock)
    assert isinstance(body, list) and len(body) == 2
    assert body[0]["from"] == "customers"
    assert body[1]["where"] == {"segment": "cat_owner"}


def test_non_2xx_raises_aito_error(client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://example.aito.app/api/v1/_predict",
        method="POST",
        status_code=400,
        text='{"error": "bad query"}',
    )
    with pytest.raises(AitoError) as excinfo:
        client.predict(table="products", where={}, predict_field="dietary")
    assert excinfo.value.status_code == 400
    assert "bad query" in str(excinfo.value)


# ── Call tracing: where a call's time actually went ──────────────────


def test_trace_classifies_cold_slow_and_healthy_calls(caplog):
    """The latency pill reports Aito's own `x-aitoai-response-time` and
    discards the wall clock. That is the right story to tell — it is
    what the engine cost — but it hides the two things worth diagnosing:
    a cold slice, and time spent outside Aito. A multi-second response
    can show "aito 11ms" on the pill.

    So the client traces both. Quiet at DEBUG normally, WARNING only
    when a call crosses a threshold, so it stays readable in a live log.
    """
    import logging

    from src.aito_client import _trace_call

    with caplog.at_level(logging.DEBUG, logger="aito.client"):
        _trace_call("/_recommend", aito_ms=14742.0, wall_ms=15520.0)
        _trace_call("/_search", aito_ms=5.0, wall_ms=900.0)
        _trace_call("/_predict", aito_ms=120.0, wall_ms=160.0)

    by_level = {r.levelname: r.getMessage() for r in caplog.records}
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]

    assert any("cold slice" in m for m in warnings), warnings
    assert any("overhead dominates" in m for m in warnings), warnings
    assert len(warnings) == 2, "a healthy call must not warn"
    assert "DEBUG" in by_level

    # The numbers a reader needs to attribute the time are all present.
    cold = next(m for m in warnings if "cold slice" in m)
    assert "wall=15520ms" in cold and "aito=14742ms" in cold and "overhead=778ms" in cold


def test_trace_handles_a_missing_aito_header():
    """No `x-aitoai-response-time` (errors, mocks) must not raise."""
    import logging

    from src.aito_client import _trace_call

    logging.getLogger("aito.client").setLevel(logging.DEBUG)
    _trace_call("/_search", aito_ms=None, wall_ms=42.0)  # must not raise

"""A public demo (`PUBLIC_DEMO=1`) sends its database reads only, whatever key it is given."""

import pytest

from src.aito_client import ReadOnlyClientError

WRITES = [("POST", "/data/aito_cache"), ("POST", "/data/_delete"), ("POST", "/data/_modify"),
          ("PUT", "/schema/aito_cache"), ("DELETE", "/schema/products"), ("POST", "/_envs")]


@pytest.fixture
def public_app(monkeypatch, request):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setenv("AITO_SANDBOX_URL", "")
    monkeypatch.setenv("AITO_SANDBOX_API_KEY", "")
    return request.getfixturevalue("app_module")


@pytest.mark.parametrize("method, path", WRITES)
@pytest.mark.parametrize("client", ["aito", "uci_aito"])
def test_a_write_is_refused_before_it_is_sent(public_app, httpx_mock, client, method, path):
    with pytest.raises(ReadOnlyClientError):
        getattr(public_app, client)._request(method, path, json={})
    assert not [r for r in httpx_mock.get_requests() if r.method != "GET"]


def test_the_pages_queries_still_go_through(public_app, httpx_mock):
    httpx_mock.add_response(method="POST", json={"total": 3, "hits": []})
    assert public_app.aito.search("products", limit=0)["total"] == 3


def test_at_start_a_missing_cache_or_snapshot_table_is_not_created(public_app, httpx_mock, monkeypatch):
    from src import cache, precompute_store
    monkeypatch.setattr(cache, "PUBLIC_DEMO", True)
    monkeypatch.setattr(precompute_store, "_aito", None)
    httpx_mock.add_response(method="GET", json={"schema": {}}, is_reusable=True, is_optional=True)
    cache.init_persistent_cache(public_app.aito)
    precompute_store.init(public_app.aito)
    assert not [r for r in httpx_mock.get_requests() if r.method != "GET"]

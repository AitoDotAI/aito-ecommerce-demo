"""What another site, or any visitor, can read from the API.

Two things are checked: which origins CORS lets read a response (the page is
served from the API's own origin, so none unless `CORS_ORIGINS` names some),
and what a 502 says when Aito fails (in `PUBLIC_DEMO` mode a fixed message;
the detail goes to the server log). The app is imported offline
(`app_module` in conftest), and every Aito call is stubbed.
"""

import logging

import pytest
from fastapi.testclient import TestClient

from src.aito_client import AitoError

ELSEWHERE = "https://elsewhere.example"
# What Aito answered, as `AitoClient._request` puts it into the error's message.
AITO_DETAIL = "Aito returned 400 for POST /_predict: field 'secret_column' is not in table 'customers'"


def import_app(request, monkeypatch, *, public: bool, cors_origins: str | None = None):
    """`src.app` imported with these settings: CORS is configured once, at import."""
    if public:
        monkeypatch.setenv("PUBLIC_DEMO", "1")
    else:
        monkeypatch.setenv("PUBLIC_DEMO", "0")
    if cors_origins is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("CORS_ORIGINS", cors_origins)
    return request.getfixturevalue("app_module")


def allowed_origin(app_module, origin: str) -> str | None:
    response = TestClient(app_module.app).get("/version", headers={"Origin": origin})
    return response.headers.get("access-control-allow-origin")


# ── CORS ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("public", [False, True])
def test_without_cors_origins_no_other_site_may_read_the_api(request, monkeypatch, public):
    app_module = import_app(request, monkeypatch, public=public)

    assert allowed_origin(app_module, ELSEWHERE) is None


def test_cors_origins_names_the_sites_that_may_read_the_api_outside_public_mode_too(request, monkeypatch):
    app_module = import_app(request, monkeypatch, public=False, cors_origins=f"{ELSEWHERE}, https://other.example")

    assert allowed_origin(app_module, ELSEWHERE) == ELSEWHERE
    assert allowed_origin(app_module, "https://third.example") is None


def test_cors_origins_names_the_sites_that_may_read_the_api_in_public_mode(request, monkeypatch):
    app_module = import_app(request, monkeypatch, public=True, cors_origins=ELSEWHERE)

    assert allowed_origin(app_module, ELSEWHERE) == ELSEWHERE


# ── What a 502 says ──────────────────────────────────────────────────


def search_failing_in_aito(app_module, monkeypatch) -> TestClient:
    """A route that maps AitoError itself (`/api/smart-search`), with Aito failing."""
    def failing(*args, **kwargs):
        raise AitoError(AITO_DETAIL, status_code=400, body="the response body")
    monkeypatch.setattr(app_module, "smart_search", failing)
    monkeypatch.setattr(app_module.release_gate, "state", "ready")
    return TestClient(app_module.app)


def unmapped_aito_failure(app_module) -> TestClient:
    """A route that leaves AitoError to the app's exception handler."""
    def raises():
        raise AitoError(AITO_DETAIL, status_code=400, body="the response body")
    app_module.app.add_api_route("/raises-aito-error", raises, methods=["GET"])
    # Routes match in order, and when frontend/out/ is built src/app.py mounts it at "/", which would answer this path with a 404 first
    # (td-20261224201111526797). Put the test's route ahead of that mount.
    routes = app_module.app.router.routes
    routes.insert(0, routes.pop())
    return TestClient(app_module.app)


@pytest.mark.parametrize("path, client_for", [
    ("/api/smart-search", lambda app_module, monkeypatch: search_failing_in_aito(app_module, monkeypatch)),
    ("/raises-aito-error", lambda app_module, monkeypatch: unmapped_aito_failure(app_module)),
])
def test_in_public_mode_a_502_says_aito_failed_and_the_log_says_why(request, monkeypatch, caplog, path, client_for):
    app_module = import_app(request, monkeypatch, public=True)
    client = client_for(app_module, monkeypatch)

    with caplog.at_level(logging.WARNING):
        response = client.get(path)

    assert response.status_code == 502
    assert "secret_column" not in response.text
    assert response.json()["error"] == "The prediction service failed. The details are in the server log."
    assert AITO_DETAIL in caplog.text


@pytest.mark.parametrize("path, client_for", [
    ("/api/smart-search", lambda app_module, monkeypatch: search_failing_in_aito(app_module, monkeypatch)),
    ("/raises-aito-error", lambda app_module, monkeypatch: unmapped_aito_failure(app_module)),
])
def test_outside_public_mode_a_502_carries_aitos_answer_for_the_developer(request, monkeypatch, path, client_for):
    app_module = import_app(request, monkeypatch, public=False)

    response = client_for(app_module, monkeypatch).get(path)

    assert response.status_code == 502
    assert response.json() == {"error": AITO_DETAIL, "status_code": 400}

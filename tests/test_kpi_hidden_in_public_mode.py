"""The KPI dashboard is not part of the public demo yet (CPO 31.12.2026): its page and its API answer 404 when `PUBLIC_DEMO=1`.

Why: on generated data it shows growth of +285 % from a year earlier and a next-month forecast, and its "Top drivers" and
"Top actions" are empty; nobody has said it is meant for visitors. Without `PUBLIC_DEMO` (a local run, the tests) it stays.
The app is imported offline (`app_module` in conftest) with the setting, since the routes are chosen at import.
"""

from fastapi.testclient import TestClient


def client(request, monkeypatch, *, public: bool) -> TestClient:
    monkeypatch.setenv("PUBLIC_DEMO", "1" if public else "0")
    app_module = request.getfixturevalue("app_module")
    monkeypatch.setattr(app_module.release_gate, "state", "ready")   # data routes answer 503 until the release is checked, ahead of the route
    return TestClient(app_module.app)


def test_the_kpi_api_answers_404_in_public_mode(request, monkeypatch):
    c = client(request, monkeypatch, public=True)

    assert c.get("/api/kpi/v1/choices").status_code == 404
    assert c.get("/api/kpi/v1/series?kpi=revenue").status_code == 404


def test_the_kpi_page_answers_404_in_public_mode_even_when_the_built_frontend_is_served(request, monkeypatch):
    c = client(request, monkeypatch, public=True)

    assert c.get("/kpis/").status_code == 404
    assert c.get("/kpis").status_code == 404
    # A test run has no built frontend, so a 404 alone would pass either way: the app must hold a route of its own that
    # answers first, ahead of the static mount that serves the page in a deployed image.
    routes = request.getfixturevalue("app_module").app.routes
    assert any(getattr(r, "path", "").startswith("/kpis") for r in routes)


def test_the_kpi_api_is_routed_without_public_mode(request, monkeypatch):
    c = client(request, monkeypatch, public=False)

    assert c.get("/api/kpi/v1/choices").status_code != 404

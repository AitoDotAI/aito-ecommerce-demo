"""The KPI dashboard is not part of the public demo yet (CPO 31.12.2026): its page and its API answer 404 when `PUBLIC_DEMO=1`.

Why: on generated data it shows growth of +285 % from a year earlier and a next-month forecast, and its "Top drivers" and
"Top actions" are empty; nobody has said it is meant for visitors. Without `PUBLIC_DEMO` (a test run) it stays. `./do dev` sets `PUBLIC_DEMO=1`, so a local dev app hides it too: run it with `PUBLIC_DEMO=0`.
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


def test_the_kpi_page_answers_404_by_any_method_and_any_number_of_slashes_in_public_mode(request, monkeypatch):
    c = client(request, monkeypatch, public=True)
    app_module = request.getfixturevalue("app_module")

    # The hiding must be the app's own answer: a test run has no built frontend, so any 404 would pass. That is why GET is compared with the
    # middleware's body. HEAD has no body to compare, so its 404 alone would pass without the middleware here; the GET and `//` cases carry
    # the proof, and HEAD is read once on the deployed build (`curl -I /kpis/`, after the deploy).
    for path in ("/kpis", "/kpis/", "//kpis/", "///kpis", "/kpis/?kpi=churn", "/api/kpi/v1/choices", "//api/kpi/v1/series"):
        for method in ("GET", "HEAD"):
            response = c.request(method, "http://testserver" + path)   # spelled out, or "//kpis/" parses as a host
            assert response.status_code == 404, f"{method} {path}"
            if method == "GET":
                assert response.json() == {"detail": app_module.KPI_HIDDEN_DETAIL}, path


def test_the_kpi_api_is_routed_without_public_mode(request, monkeypatch):
    c = client(request, monkeypatch, public=False)

    assert c.get("/api/kpi/v1/choices").status_code != 404

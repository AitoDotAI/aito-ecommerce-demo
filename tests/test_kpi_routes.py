"""The KPI API (td-20261222084704024462; CPO 23.12, option H): the agent tool calls these routes, so the dashboard and the tool give the same answer
from one implementation. Read-only (GET only), versioned in the path, every answer with its kind. Errors: a wrong choice is 400 code "choice" (the
tool hands the message to the model as is); a read cut short is 503 code "read"; an engine failure is 502 code "engine" with the error's class and
status only, never the engine's body. Never a 200 with a partial figure.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import kpi_answers as ka
from src.aito_client import AitoError
from src.kpi_routes import make_router
from tests.test_kpi_answers import fake_query


def client_for(query):
    from tests.test_kpi_drivers import FakeClient
    app = FastAPI()
    app.include_router(make_router(lambda: query, client_factory=lambda: FakeClient()))
    return TestClient(app)


def test_choices_and_series_answer_what_the_module_answers():
    q = fake_query()
    c = client_for(q)
    assert c.get("/api/kpi/v1/choices").json() == ka.kpis(q)
    assert c.get("/api/kpi/v1/series", params={"kpi": "revenue"}).json() == ka.kpi_series(q, "revenue")
    got = c.get("/api/kpi/v1/series", params={"kpi": "revenue", "segment": "channel:paid_search"}).json()
    assert got == ka.kpi_series(q, "revenue", {"channel": "paid_search"})


def test_a_wrong_choice_is_a_400_with_the_choices():
    c = client_for(fake_query())
    r = c.get("/api/kpi/v1/series", params={"kpi": "profit"})
    assert r.status_code == 400
    assert r.json() == {"error": {"code": "choice", "message": "kpi 'profit' is not one of: revenue, margin, orders, aov, churn"}}
    r = c.get("/api/kpi/v1/series", params={"kpi": "revenue", "segment": "channel"})          # no value: refused, not guessed
    assert r.status_code == 400 and r.json()["error"]["code"] == "choice"


def test_a_read_cut_short_is_a_503_never_a_partial_figure():
    tables = {**fake_query.__defaults__[0], "orders": [{"order_id": f"O{i}", "customer_id": "C1", "month": "2025-11", "total_eur": 1.0} for i in range(7)]}
    q = fake_query(tables, page_cap=2, capped_table="orders")
    app = FastAPI()
    app.include_router(make_router(lambda: q, page=3))
    r = TestClient(app).get("/api/kpi/v1/series", params={"kpi": "orders"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "read"


def test_an_engine_failure_is_a_502_with_its_class_and_status_only():
    def failing(op, body):
        raise AitoError("Aito returned 500 for POST /_search: {\"secret\": \"customer CUST-00042\"}", status_code=500)
    r = client_for(failing).get("/api/kpi/v1/choices")
    assert r.status_code == 502
    assert r.json() == {"error": {"code": "engine", "message": "the data could not be read (AitoError, status 500)"}}
    assert "CUST" not in r.text


def test_the_routes_are_read_only():
    c = client_for(fake_query())
    for path in ("/api/kpi/v1/choices", "/api/kpi/v1/series"):
        assert c.post(path).status_code == 405
        assert c.delete(path).status_code == 405


# ── canned API responses for aito-agent-frame's offline test (keyed by method, path and query), pinned here so they cannot drift ──

CANNED_REQUESTS = [
    ("GET", "/api/kpi/v1/choices", {}),
    *[("GET", "/api/kpi/v1/series", {"kpi": k}) for k in ka.KPIS],
    ("GET", "/api/kpi/v1/series", {"kpi": "revenue", "segment": "channel:paid_search"}),
    ("GET", "/api/kpi/v1/series", {"kpi": "churn", "segment": "pets:dog"}),
    ("GET", "/api/kpi/v1/series", {"kpi": "profit"}),                          # a 400 "choice", for the tool's teaching-error path
    ("GET", "/api/kpi/v1/series", {"kpi": "revenue", "segment": "channel:tv"}),
    ("GET", "/api/kpi/v1/drivers", {"kpi": "churn"}),                          # answered (churn, shop-wide)
    ("GET", "/api/kpi/v1/drivers", {"kpi": "revenue"}),                        # available: false, a known gap (200)
    ("GET", "/api/kpi/v1/drivers", {"kpi": "churn", "segment": "channel:email"}),
    ("GET", "/api/kpi/v1/forecast", {"kpi": "churn"}),                         # answered: Aito's expected leavers
    ("GET", "/api/kpi/v1/forecast", {"kpi": "churn", "segment": "pets:dog"}),
    ("GET", "/api/kpi/v1/forecast", {"kpi": "revenue"}),                       # available: false until aito_why.seasonal_range
    ("GET", "/api/kpi/v1/actions", {"kpi": "churn"}),                          # answered: the best action per likely leaver, counted
    ("GET", "/api/kpi/v1/actions", {"kpi": "revenue"}),                        # available: false (no recorded actions)
    ("GET", "/api/kpi/v1/why-moved", {"kpi": "revenue", "month": "2025-12"}),  # answered: the exact split by channel and pets
    ("GET", "/api/kpi/v1/why-moved", {"kpi": "margin", "month": "2025-12", "segment": "pets:dog"}),
    ("GET", "/api/kpi/v1/why-moved", {"kpi": "aov", "month": "2025-12"}),      # available: false (a ratio)
    ("GET", "/api/kpi/v1/why-moved", {"kpi": "revenue", "month": "2025-11"}),  # 400: no month before it, with the choices
]


def canned_responses() -> list[dict]:
    # the churn scores, spends and per-customer action rankings are the fakes of tests/test_kpi_actions.py, swapped in only while the canned
    # answers are built
    from src import churn_risk, retention_actions, retention_service
    # (one score list, SCORED of tests/test_kpi_actions.py, serves both the churn forecast and the actions)
    from tests.test_kpi_actions import SCORED, SPEND, _ranked
    real = (churn_risk.score_active_customers, retention_service.spend_last_12_months, retention_actions.ranked_actions_for)
    churn_risk.score_active_customers = lambda client: list(SCORED)
    retention_service.spend_last_12_months = lambda client, ids: {i: SPEND[i] for i in ids}
    retention_actions.ranked_actions_for = _ranked
    from src import cache
    cache.clear()                                  # the scores are kept once per release (ka._active_scores): only the fakes' may answer
    try:
        c = client_for(fake_query())
        out = []
        for method, path, params in CANNED_REQUESTS:
            r = c.request(method, path, params=params)
            out.append({"method": method, "path": path, "query": params, "status": r.status_code, "body": r.json()})
        return out
    finally:
        churn_risk.score_active_customers, retention_service.spend_last_12_months, retention_actions.ranked_actions_for = real
        cache.clear()


def test_the_canned_api_responses_match_the_routes():
    import json
    from pathlib import Path
    canned = json.loads((Path(__file__).parent / "fixtures" / "kpi_api_canned.json").read_text())
    assert canned["responses"] == canned_responses(), "regenerate tests/fixtures/kpi_api_canned.json (see its `about`)"


def response_shape(value):
    """The shape of an answer: its keys and value types, not its values (a list by the union of its items' shapes). A field added, removed,
    renamed or retyped changes it; a number changing does not."""
    if isinstance(value, dict):
        return {k: response_shape(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        shapes = {json_dumps(response_shape(v)) for v in value}
        return ["list", sorted(shapes)]
    return "number" if isinstance(value, (int, float)) and not isinstance(value, bool) else type(value).__name__


def json_dumps(value):
    import json
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def shape_sha256(responses):
    import hashlib
    return hashlib.sha256(json_dumps([[r["method"], r["path"], r["status"], response_shape(r["body"])] for r in responses]).encode()).hexdigest()


def test_the_canned_fixture_is_versioned_by_its_shape():
    """CPO 24.12: the shape is not frozen until Antti's OK of the BI set, so it is versioned. aito-agent-frame reads `schema_version`; a change
    of shape without a new version fails here (bump `schema_version` and set `shape_sha256` to the printed value)."""
    import json
    from pathlib import Path
    canned = json.loads((Path(__file__).parent / "fixtures" / "kpi_api_canned.json").read_text())
    assert isinstance(canned["schema_version"], int) and canned["shape_frozen"] is False
    assert canned["shape_sha256"] == shape_sha256(canned["responses"]), f"the shape changed: bump schema_version; shape_sha256 = {shape_sha256(canned['responses'])}"

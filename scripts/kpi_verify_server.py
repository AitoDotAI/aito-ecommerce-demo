"""The KPI API for the KPI dashboard's verification (ADR 0065), on loopback, with NO Aito.

The routes are the real ones (src/kpi_routes.py over src/kpi_answers.py). Their `_search` reads are answered from the generated data files in
data/ (the same rows the demo loads into Aito), so the counted and arithmetic answers (series, why it moved, the seasonal forecast) are the
real numbers of the generated shop. The three answers that need Aito's predictions (churn drivers, the churn forecast, the actions) come from
the test fakes (tests/test_kpi_drivers.py, tests/test_kpi_actions.py), and a report must say so.

    PYTHONPATH=. uv run python scripts/kpi_verify_server.py [--port 8612]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from src import churn_risk, retention_actions, retention_service
from src.kpi_routes import make_router
from tests.test_kpi_actions import SCORED, SPEND, _ranked
from tests.test_kpi_answers import fake_query
from tests.test_kpi_drivers import FakeClient

DATA = Path(__file__).resolve().parent.parent / "data"
TABLES = ("customers", "orders", "order_lines", "product_states", "inventory", "customer_months")


def app() -> FastAPI:
    tables = {t: json.loads((DATA / f"{t}.json").read_text()) for t in TABLES}
    churn_risk.score_active_customers = lambda client: list(SCORED)
    retention_service.spend_last_12_months = lambda client, ids: {i: SPEND[i] for i in ids}
    retention_actions.ranked_actions_for = _ranked
    api = FastAPI()
    api.include_router(make_router(lambda: fake_query(tables), client_factory=lambda: FakeClient()))
    return api


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8612)
    uvicorn.run(app(), host="127.0.0.1", port=parser.parse_args().port, log_level="warning")

"""The KPI API for the KPI dashboard's verification (ADR 0065), on loopback, with NO Aito.

The routes are the real ones (src/kpi_routes.py over src/kpi_answers.py). Their `_search` reads are answered from the generated data files in
data/ (the same rows the demo loads into Aito), so the counted and arithmetic answers (series, why it moved, the seasonal forecast) are the
real numbers of the generated shop. The three answers that need Aito's predictions (churn drivers, the churn forecast, the actions) come from
the test fakes (tests/test_kpi_drivers.py, tests/test_kpi_actions.py), and a report must say so.

With --live-aito they come from a real engine instead, through the app's own AitoClient and nothing faked: the engine named by
AITO_API_URL and AITO_ENV, which must be a LOOPBACK one holding the generated customers, customer_months, customer_actions and
action_contexts (anything else is refused before the first request).

    PYTHONPATH=. uv run python scripts/kpi_verify_server.py [--port 8612] [--live-aito]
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


def live_client():
    from urllib.parse import urlparse

    from src.aito_client import AitoClient
    from src.config import load_config
    config = load_config()
    host = urlparse(config.aito_api_url).hostname
    if host not in ("127.0.0.1", "localhost", "::1") or config.aito_env == "master":
        raise SystemExit(f"--live-aito needs a loopback engine and a named env, not {config.aito_api_url} env {config.aito_env}")
    return AitoClient(config)


def app(live_aito: bool = False) -> FastAPI:
    tables = {t: json.loads((DATA / f"{t}.json").read_text()) for t in TABLES}
    if live_aito:
        client = live_client()
        factory = lambda: client
    else:
        churn_risk.score_active_customers = lambda client: list(SCORED)
        retention_service.spend_last_12_months = lambda client, ids: {i: SPEND[i] for i in ids}
        retention_actions.ranked_actions_for = _ranked
        factory = lambda: FakeClient()
    api = FastAPI()
    api.include_router(make_router(lambda: fake_query(tables), client_factory=factory))
    return api


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8612)
    parser.add_argument("--live-aito", action="store_true")
    args = parser.parse_args()
    uvicorn.run(app(args.live_aito), host="127.0.0.1", port=args.port, log_level="warning")

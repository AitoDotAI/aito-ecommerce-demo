"""The KPI API for the KPI dashboard's verification (ADR 0065), on loopback, with NO Aito.

The routes are the real ones (src/kpi_routes.py over src/kpi_answers.py). Their `_search` reads are answered from the generated data files in
data/ (the same rows the demo loads into Aito), so the counted and arithmetic answers (series, why it moved, the seasonal forecast) are the
real numbers of the generated shop. The three answers that need Aito's predictions (churn drivers, the churn forecast, the actions) come from
the test fakes (tests/test_kpi_drivers.py, tests/test_kpi_actions.py), and a report must say so.

With --live-aito they come from a real engine instead, through the app's own AitoClient and nothing faked: the engine named by
AITO_API_URL and AITO_ENV, which must be a LOOPBACK one holding the generated customers, customer_months, customer_actions and
action_contexts (anything else is refused before the first request).

With --live-reads as well, the counted and arithmetic answers read that engine too, exactly as the app wires them (src/app.py: `_search`
through the client), so a cold first screen is the app's own cold path; the engine must then also hold orders, order_lines, product_states
and inventory.

With --warm as well, the churn scores are warmed in a background thread at start, as src/cache_warmup.warm_all does in the app when the
release gate turns ready (only that step: the app's other warm-ups need tables this server does not read). It prints
"warm: kpi churn scores (<ms> ms, <n> customers)" when done, or the failure.

    PYTHONPATH=. uv run python scripts/kpi_verify_server.py [--port 8612] [--live-aito [--live-reads] [--warm]]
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


def warm_in_background(client) -> None:
    import threading
    import time

    from src.kpi_answers import warm_churn_scores

    def run():
        t0 = time.perf_counter()
        try:
            n = warm_churn_scores(client)
            print(f"warm: kpi churn scores ({int((time.perf_counter() - t0) * 1000)} ms, {n} customers)", flush=True)
        except Exception as exc:
            print(f"warm ERR kpi churn scores: {type(exc).__name__}: {exc}", flush=True)
    threading.Thread(target=run, daemon=True).start()


def app(live_aito: bool = False, live_reads: bool = False, warm: bool = False) -> FastAPI:
    if live_reads and not live_aito:
        raise SystemExit("--live-reads needs --live-aito")
    if warm and not live_aito:
        raise SystemExit("--warm needs --live-aito")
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
    if live_reads:
        query_factory = lambda: lambda op, body: client._request("POST", f"/{op}", json=body)   # as src/app.py
    else:
        query_factory = lambda: fake_query(tables)
    api.include_router(make_router(query_factory, client_factory=factory))
    if warm:
        warm_in_background(client)
    return api


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8612)
    parser.add_argument("--live-aito", action="store_true")
    parser.add_argument("--live-reads", action="store_true")
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    uvicorn.run(app(args.live_aito, args.live_reads, args.warm), host="127.0.0.1", port=args.port, log_level="warning")

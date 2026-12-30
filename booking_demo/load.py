"""Load the generated booking world into an Aito instance. Local engines only: it refuses any other URL.

Run: `AITO_API_URL=http://127.0.0.1:9031 uv run python -m booking_demo.load [seed]` (after `python -m booking_demo.report`).
"""

from __future__ import annotations

import json
import sys

from booking_demo.report import DATA_DIR
from booking_demo.schema import SCHEMAS
from src.aito_client import AitoClient, AitoError
from src.config import load_config

BATCH = 1000


def require_local(url: str) -> None:
    if not url.startswith(("http://127.0.0.1:", "http://localhost:", "http://[::1]:")):
        raise SystemExit(f"booking_demo.load writes only to a local engine, not to {url}")


def main() -> None:
    config = load_config(use_dotenv=False)
    require_local(config.aito_api_url)
    client = AitoClient(config)
    for table in reversed(SCHEMAS):   # the linkers first: a reload starts from empty tables
        try:
            client._request("DELETE", f"/schema/{table}")
        except AitoError as error:
            if error.status_code != 404:
                raise
    for table, schema in SCHEMAS.items():
        client._request("PUT", f"/schema/{table}", json=schema)
    for table in SCHEMAS:
        rows = json.loads((DATA_DIR / f"{table}.json").read_text())
        for i in range(0, len(rows), BATCH):
            client._request("POST", f"/data/{table}/batch", json=rows[i:i + BATCH])
        client._request("POST", f"/data/{table}/optimize", json={})
        print(f"{table}: {len(rows)} rows")


if __name__ == "__main__":
    main()

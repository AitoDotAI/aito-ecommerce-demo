"""Probe: does the engine count Acquisition conversion's one-population form the same as the old two counts? (aito-ecommerce-demo #234)

Loads a stratified sample of the release's `contexts` (the free image caps a collection at about 10,000 rows; the release has 61,143) into a v2
collection on a LOOPBACK engine, then for each of the six sources asks:
  old: count(source, surface=landing) and count(source, first_order=true)          (the two counts the app summed)
  new: the bodies `src.acquisition_service.source_queries` builds TODAY             (one population, and its first orders)
and asserts new population == old landing + old first orders, new first orders == old first orders, and both equal the sample's own counts.
The full-release equality (the two sets disjoint, first_order a boolean everywhere) is tests/test_acquisition_service.py's.
Run: AITO_PROBE_URL=http://127.0.0.1:<port> uv run python scripts/probe_conversion_population.py   (refuses a non-loopback URL)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.acquisition_service import SOURCES, source_queries  # noqa: E402

BASE = os.environ.get("AITO_PROBE_URL", "")
if urlparse(BASE).hostname not in ("127.0.0.1", "localhost", "::1"):
    sys.exit(f"refusing a non-loopback engine URL: {BASE!r}")
TABLE = "contexts"
PER_SOURCE = {"landing": 1100, "first": 200, "other": 300}   # <= 9,600 rows in all: under the free image's cap


def call(method: str, path: str, body=None, ok=(200, 201)):
    req = urllib.request.Request(f"{BASE}{path}", method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-api-key": "local"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode()
            status = r.status
    except urllib.error.HTTPError as e:
        text, status = e.read().decode(), e.code
    if status not in ok:
        sys.exit(f"{method} {path} answered {status}: {text[:400]}")
    return json.loads(text) if text else None


def sample() -> list[dict]:
    rows = json.loads((ROOT / "data" / "contexts.json").read_text())
    taken, out = defaultdict(lambda: defaultdict(int)), []
    for r in rows:
        kind = "landing" if r["surface"] == "landing" else "first" if r["first_order"] is True else "other"
        if taken[r["source"]][kind] < PER_SOURCE[kind]:
            taken[r["source"]][kind] += 1
            out.append({"context_id": r["context_id"], "source": r["source"], "surface": r["surface"], "first_order": r["first_order"]})
    return out


def total(where: dict) -> int:
    return call("POST", "/api/v2/_search", {"from": TABLE, "where": where, "limit": 0})["total"]


def main() -> None:
    print(json.dumps({"engine_image": os.environ.get("ENGINE_IMAGE", "(not given)"),
                      "version": call("GET", "/api/v2/version", ok=(200, 404))}))
    rows = sample()
    call("DELETE", f"/api/v2/schema/{TABLE}", ok=(200, 404))
    call("PUT", f"/api/v2/schema/{TABLE}", {"type": "collection", "primaryKey": ["context_id"], "columns": {
        "context_id": {"type": "String"}, "source": {"type": "String"}, "surface": {"type": "String"}, "first_order": {"type": "Boolean"}}})
    for i in range(0, len(rows), 100):
        call("POST", f"/api/v2/data/{TABLE}/batch", rows[i:i + 100])
    print(f"loaded {len(rows)} sample rows")
    failures = 0
    for source in SOURCES:
        expected_landing = sum(1 for r in rows if r["source"] == source and r["surface"] == "landing")
        expected_first = sum(1 for r in rows if r["source"] == source and r["first_order"] is True)
        old_landing = total({"source": source, "surface": "landing"})
        old_first = total({"source": source, "first_order": True})
        new_population_q, new_first_q = source_queries(source)[:2]
        new_population, new_first = total(new_population_q["where"]), total(new_first_q["where"])
        ok = (new_population == old_landing + old_first == expected_landing + expected_first
              and new_first == old_first == expected_first)
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'} {source}: old {old_landing} + {old_first} = {old_landing + old_first}; "
              f"new population {new_population}, new first orders {new_first}; sample {expected_landing} + {expected_first}")
    call("DELETE", f"/api/v2/schema/{TABLE}", ok=(200, 404))
    if failures:
        sys.exit(f"{failures} of {len(SOURCES)} sources differ")
    print(f"all {len(SOURCES)} sources: the one-population form counts the same as the two counts")


if __name__ == "__main__":
    main()

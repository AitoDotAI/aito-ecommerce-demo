"""Time the /kpis/ first screen (td-20261224134954634400)'s requests as the page sends them, against the KPI verify server on loopback.

Phase 1 (concurrent, as page.tsx): choices, the five series, and the revenue panel's drivers, forecast and actions.
Phase 2: why-moved for revenue's latest month (the page sends it once the series has answered).
Phase 3 (concurrent): the churn panel's four, as a click on the churn card.
Prints one JSON document: per request status and seconds, and each phase's wall time.

    PYTHONPATH=. python scripts/kpi_verify_server.py --live-aito --live-reads &   # a loopback engine holding the generated tables
    python scripts/kpi_first_screen_timing.py [http://127.0.0.1:8612/api/kpi/v1]

A cold run is one after a fresh engine JVM AND a fresh verify server (nothing cached in either)."""

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8612/api/kpi/v1"
KPIS = ["revenue", "margin", "orders", "aov", "churn"]


def get(path):
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(BASE + path, timeout=300) as r:
            status, body = r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        status, body = e.code, json.loads(e.read() or b"{}")
    return {"path": path, "status": status, "s": round(time.perf_counter() - t, 3)}, body


def phase(paths):
    t = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(paths)) as pool:
        out = list(pool.map(get, paths))
    return round(time.perf_counter() - t, 3), out


def run():
    started = time.perf_counter()
    p1 = ["/choices"] + [f"/series?kpi={k}" for k in KPIS] + [f"/{b}?kpi=revenue" for b in ("drivers", "forecast", "actions")]
    w1, r1 = phase(p1)
    revenue = next(body for (meta, body) in r1 if meta["path"] == "/series?kpi=revenue")
    latest = revenue["points"][-1]["month"]
    w2, r2 = phase([f"/why-moved?kpi=revenue&month={latest}"])
    first_screen = round(time.perf_counter() - started, 3)
    churn = next(body for (meta, body) in r1 if meta["path"] == "/series?kpi=churn")
    cl = churn["points"][-1]["month"]
    w3, r3 = phase([f"/{b}?kpi=churn" for b in ("drivers", "forecast", "actions")] + [f"/why-moved?kpi=churn&month={cl}"])
    return {"first_screen_s": first_screen, "phase1_wall_s": w1, "phase2_wall_s": w2, "churn_panel_wall_s": w3,
            "requests": [m for m, _ in r1 + r2 + r3]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))

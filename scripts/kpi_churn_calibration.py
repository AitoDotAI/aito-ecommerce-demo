"""Does the churn forecast's Σp come out near what happens? A held-out check of the score the KPI dashboard sums (ADR 0065).

The dashboard's churn forecast adds up each active customer's Aito P(no order in the three months after their latest order). Accuracy is
measured already (Evidence › Model checks: 0.91 on 2026-01), but a sum needs the probabilities themselves to be right on average. So: every
buyer-month of a TEST month is scored with the production body (churn_risk.predict_body, the same features), except that Aito learns only
from months up to TRAIN_UNTIL (as the model check does), and Σp is set against how many of them did go three months without an order.
Reported per test month, with the expected count's 95 % range under independence. Read-only; needs an engine holding customer_months.

    AITO_API_URL=http://127.0.0.1:9171 AITO_ENV=ecommerce-rnd PYTHONPATH=. python scripts/kpi_churn_calibration.py
"""

from __future__ import annotations

import hashlib
import json
import math

from src.aito_client import AitoClient
from src.catalogue_reads import read_all
from src.churn_risk import FEATURES, evidence_of
from src.config import load_config

# Learn from months whose three-month follow-up ended before the test month, as Evidence › Model checks does.
CASES = [("2025-10", "2026-01"), ("2025-09", "2025-12"), ("2025-08", "2025-11")]
BATCH = 100


def body(evidence: dict, train_until: str) -> dict:
    population = {"from": "customer_months", "where": {"month": {"$lte": train_until}, "purchases": {"$gte": 1}}}
    return {"from": population, "where": evidence, "predict": "churned_in_3_months", "limit": 2, "select": ["$p", "feature"]}


def check(client: AitoClient, train_until: str, test_month: str) -> dict:
    rows = sorted(read_all(client, "customer_months", where={"month": test_month, "purchases": {"$gte": 1}}), key=lambda r: r["customer_month_id"])
    ps = []
    for i in range(0, len(rows), BATCH):
        answers = client.batch([body(evidence_of(r), train_until) for r in rows[i:i + BATCH]])
        for a in answers:
            ps.append(next(float(h["$p"]) for h in a["hits"] if h["feature"] is True))
    observed = sum(r["churned_in_3_months"] is True for r in rows)
    expected = sum(ps)
    se = math.sqrt(sum(p * (1 - p) for p in ps))
    return {"train_until": train_until, "test_month": test_month, "buyers": len(rows), "observed": observed,
            "expected": round(expected, 1), "range_95": [round(expected - 1.96 * se, 1), round(expected + 1.96 * se, 1)],
            "observed_inside": expected - 1.96 * se <= observed <= expected + 1.96 * se,
            "ratio_observed_to_expected": round(observed / expected, 2) if expected else None, "features": FEATURES,
            # every row's p, exactly, so two runs (another engine, another load) can be compared answer for answer
            "expected_exact": repr(sum(sorted(ps))),
            "p_sha256": hashlib.sha256(json.dumps([[r["customer_month_id"], p] for r, p in zip(rows, ps)]).encode()).hexdigest()}


if __name__ == "__main__":
    client = AitoClient(load_config())
    print(json.dumps([check(client, t, m) for t, m in CASES], indent=1))

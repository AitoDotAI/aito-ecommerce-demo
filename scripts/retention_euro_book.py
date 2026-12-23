"""The Retention euro book (td-20261123174836579935): does ranking the actions by Aito's expected euros recover the
generator's planted best action, and is the order-value estimate right per spend band?

Design, seeds and bars: docs/verification/retention-euro-prereg.md. Pure parts: scripts/retention_euro_lib.py.

    AITO_API_URL=http://127.0.0.1:19851 AITO_API_KEY=local PYTHONPATH=. python scripts/retention_euro_book.py --seeds 3101 --out dev.json

Per seed: generate the PetNord fixtures with that seed into a temp dir (as scripts/planted_effects.py does), load ONLY
customers, customer_actions and action_contexts into the engine (deleting those three first), rank every customer of
action_contexts as Retention does (`src.retention_actions.ranked_actions_for`), and score it against the generator's truth.

GUARDS: the engine must be a loopback URL (a throwaway container: the load deletes tables), and a JUDGED seed runs only
when the prereg file says "Status: FROZEN" (the bar is fixed before any judged number exists).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

import data.generate_fixtures as generator
from scripts.retention_euro_lib import (
    band_value_errors, best_constant_action, paired_interval, policy_regrets, true_net, true_order_value,
)
from src import data_loader
from src.aito_client import AitoClient
from src.config import load_config
from src.retention_actions import _order_values, candidates_for, ranked_actions_for

PREREG = Path(__file__).resolve().parent.parent / "docs" / "verification" / "retention-euro-prereg.md"
DEV_SEEDS = {3101}
JUDGED_SEEDS = {3102, 3106, 3107}
TABLES = ["customers", "customer_actions", "action_contexts"]
LOOPBACK = re.compile(r"^http://(127\.0\.0\.1|localhost|\[::1\]):\d+(/.*)?$")


def _refuse(msg: str) -> None:
    print(f"refusing: {msg}", file=sys.stderr)
    sys.exit(2)


def check_guards(seeds: list[int]) -> None:
    url = os.environ.get("AITO_API_URL", "")
    if not LOOPBACK.match(url):
        _refuse(f"AITO_API_URL {url or '(unset)'} is not a loopback URL; this book deletes and reloads three tables")
    unknown = [s for s in seeds if s not in DEV_SEEDS | JUDGED_SEEDS]
    if unknown:
        _refuse(f"seeds {unknown} are neither the development seed nor a judged seed of the prereg")
    judged = [s for s in seeds if s in JUDGED_SEEDS]
    if judged and "Status: FROZEN" not in PREREG.read_text(encoding="utf-8"):
        _refuse(f"judged seeds {judged} need the prereg frozen first ({PREREG.name} does not say 'Status: FROZEN')")


def generate(seed: int) -> Path:
    out = Path(tempfile.mkdtemp(prefix=f"retention-euro-{seed}-"))
    generator.RNG_SEED, generator.DATA_DIR = seed, out
    with contextlib.redirect_stdout(io.StringIO()):
        generator.main()
    return out


def load(out: Path) -> None:
    data_loader.DATA_DIR = out
    with contextlib.redirect_stdout(io.StringIO()):
        data_loader.run(reset=True, tables=TABLES)


def score_seed(seed: int, client: AitoClient) -> dict:
    t0 = time.time()
    out = generate(seed)
    try:
        load(out)
        read = lambda name: json.loads((out / f"{name}.json").read_text(encoding="utf-8"))  # noqa: E731
        customers = {c["customer_id"]: c for c in read("customers")}
        contexts = {r["customer_id"]: r for r in read("action_contexts")}
        actions = read("customer_actions")
    finally:
        shutil.rmtree(out, ignore_errors=True)
    t_loaded = time.time()

    ids = sorted(contexts)
    ranked = {}
    for i in range(0, len(ids), 20):
        ranked.update(ranked_actions_for(client, ids[i:i + 20]))
    t_ranked = time.time()

    value = {cid: true_order_value(total_orders=customers[cid]["total_orders"], total_spent_eur=customers[cid]["total_spent_eur"]) for cid in ids}
    truth = {cid: {c.label: true_net(ranked[cid].context, c, value[cid]) for c in candidates_for(ranked[cid].context)} for cid in ids}
    constant_label, constant_picks = best_constant_action(truth)
    policies = {
        "aito": {cid: ranked[cid].best for cid in ids},
        "always_email": {cid: "Email" for cid in ids},
        "never_act": {cid: "No action" for cid in ids},
        "best_constant": constant_picks,
    }
    regrets = policy_regrets(truth, policies)
    best_truth = {cid: max(truth[cid], key=truth[cid].get) for cid in ids}

    estimates = _order_values(client, {"low", "mid", "high"})
    buyers = [(a["spend_band"], value[a["customer_id"]]) for a in actions if a["purchased_30d"] and a["customer_id"] in value]
    return {
        "seed": seed,
        "customers": len(ids),
        "q1": {
            "mean_regret_eur": {p: sum(r.values()) / len(r) for p, r in regrets.items()},
            "best_constant_action": constant_label,
            "aito_minus": {b: dict(zip(("mean", "low", "high"), paired_interval(regrets["aito"], regrets[b]))) for b in ("best_constant", "always_email", "never_act")},
            "agreement_with_truths_best": sum(policies["aito"][c] == best_truth[c] for c in ids) / len(ids),
            "aito_picks": {lab: sum(1 for c in ids if policies["aito"][c] == lab) for lab in sorted(set(policies["aito"].values()))},
        },
        "q2": band_value_errors(estimates, buyers),
        "seconds": {"generate_and_load": round(t_loaded - t0), "rank": round(t_ranked - t_loaded)},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", required=True, help="comma-separated")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    check_guards(seeds)
    client = AitoClient(load_config())
    results = [score_seed(s, client) for s in seeds]
    Path(args.out).write_text(json.dumps({"engine_image": os.environ.get("ENGINE_IMAGE"), "results": results}, indent=1) + "\n", encoding="utf-8")
    for r in results:
        q1 = r["q1"]
        print(f"seed {r['seed']}: {r['customers']} customers; mean regret EUR {json.dumps({k: round(v, 3) for k, v in q1['mean_regret_eur'].items()})}; "
              f"best constant = {q1['best_constant_action']}; agreement {q1['agreement_with_truths_best']:.3f}")
        for b, d in q1["aito_minus"].items():
            print(f"  aito − {b}: {d['mean']:+.3f} [{d['low']:+.3f}, {d['high']:+.3f}]")
        for band, e in r["q2"].items():
            print(f"  order value {band}: estimate {e['estimate']:.2f}, truth {e['truth']:.2f}, relative error {e['relative_error']:+.3f} (n={e['n']})")
        print(f"  seconds {r['seconds']}")


if __name__ == "__main__":
    main()

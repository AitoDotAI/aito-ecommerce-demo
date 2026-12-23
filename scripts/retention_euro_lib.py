"""The pure parts of the Retention euro book (td-20261123174836579935; design and bars in
docs/verification/retention-euro-prereg.md). No Aito, no files: `scripts/retention_euro_book.py` feeds them.

The TRUTH is the generator's own (data/customer_actions.py): the planted lifts (`_lifts`), the base chain, and each
customer's true order value. The app's figures (Aito's chances and its band-level `_estimate` of the order value) are
only compared against it.
"""

from __future__ import annotations

import math
import random

from data.customer_actions import BASE_CHAIN, _lifts
from src.retention_actions import Candidate

# data/customer_actions.py `_row`: spend = _typical_order_eur(customer) × exp(gauss(0, 0.35))
SPEND_SIGMA = 0.35


def true_order_value(*, total_orders: int, total_spent_eur: float) -> float:
    """The generator's mean spend of a buyer: its typical order (as `_typical_order_eur`) × exp(σ²/2)."""
    typical = 40.0 if total_orders == 0 else min(200.0, max(15.0, total_spent_eur / total_orders))
    return typical * math.exp(SPEND_SIGMA ** 2 / 2)


def true_purchase_p(ctx: dict, cand: Candidate) -> float:
    """The generator's chance of a purchase within 30 days after this action (as `_row` draws it)."""
    vis, clk, od = _lifts(cand.action, cand.voucher_eur, ctx)
    vp, cp, op = BASE_CHAIN[ctx["recency_bucket"]]
    if ctx["open_issue"] != "none":
        vp *= 0.7
    return min(.95, vp * vis) * min(.95, cp * clk) * min(.95, op * od)


def true_net(ctx: dict, cand: Candidate, order_value_eur: float) -> float:
    """Expected euros after the action's cost, by the generator's truth: p × value − (sent cost + p × cost on an order)."""
    p = true_purchase_p(ctx, cand)
    return p * order_value_eur - (cand.sent_cost_eur + p * cand.cost_on_order(order_value_eur))


def policy_regrets(truth: dict[str, dict[str, float]], policies: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
    """Per policy, per customer: the truth's best net minus the net of the policy's pick. A pick the customer may not be
    given (not among its candidates) raises: it is a bug in the policy, not a zero."""
    out: dict[str, dict[str, float]] = {}
    for name, picks in policies.items():
        out[name] = {}
        for cid, label in picks.items():
            nets = truth[cid]
            if label not in nets:
                raise KeyError(f"policy {name} picks {label!r} for {cid}, which is not among its candidates {sorted(nets)}")
            out[name][cid] = max(nets.values()) - nets[label]
    return out


def best_constant_action(truth: dict[str, dict[str, float]]) -> tuple[str, dict[str, str]]:
    """The single action with the least mean regret, chosen IN HINDSIGHT from the truth (a strong baseline). Where a
    customer may not be given it (an ad without consent), that customer gets no action, as the app would."""
    labels = sorted({label for nets in truth.values() for label in nets})

    def picks_for(label: str) -> dict[str, str]:
        return {cid: (label if label in nets else "No action") for cid, nets in truth.items()}

    def mean_regret(label: str) -> float:
        r = policy_regrets(truth, {"c": picks_for(label)})["c"]
        return sum(r.values()) / len(r)

    best = min(labels, key=lambda label: (mean_regret(label), label))
    return best, picks_for(best)


def paired_interval(a: dict[str, float], b: dict[str, float], *, resamples: int = 10_000, seed: int = 1) -> tuple[float, float, float]:
    """Mean of a − b over the same customers, with a 95 % percentile bootstrap interval (customers resampled)."""
    if a.keys() != b.keys():
        raise KeyError("paired_interval: the two policies were scored on different customers")
    keys = sorted(a)
    d = [a[k] - b[k] for k in keys]
    n = len(d)
    rng = random.Random(seed)
    means = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    return sum(d) / n, means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


# Q2 is judged on a band only with at least this many buying rows (CPO review of #237): ±10 % on a thin band says little
MIN_BAND_BUYERS = 100


def band_value_errors(estimates: dict[str, float], buyers: list[tuple[str, float]], *, min_buyers: int = MIN_BAND_BUYERS) -> dict[str, dict]:
    """Per spend band: the app's `_estimate` of a buyer's order value against the mean true order value of the buyers
    in that band (rows of customer_actions with purchased_30d, each with its customer's true order value)."""
    by_band: dict[str, list[float]] = {}
    for band, value in buyers:
        by_band.setdefault(band, []).append(value)
    out = {}
    for band, values in sorted(by_band.items()):
        if band not in estimates:
            raise KeyError(f"no estimate for spend band {band}")
        truth = sum(values) / len(values)
        out[band] = {"estimate": estimates[band], "truth": round(truth, 4), "relative_error": (estimates[band] - truth) / truth,
                     "n": len(values), "judged": len(values) >= min_buyers}
    return out


def admit_seeds(candidates: list[int], *, want: int, generate) -> tuple[list[tuple[int, object]], list[tuple[int, str]]]:
    """The prereg's seed rule: take the first `want` candidates, in the declared order, that the generator accepts. A seed
    it refuses by its OWN assertions (an AssertionError, e.g. an incident line with too few SKUs) is skipped and recorded;
    any other error is a bug and propagates. Too few admissible candidates is a loud failure, never a smaller sample."""
    admitted: list[tuple[int, object]] = []
    skipped: list[tuple[int, str]] = []
    for seed in candidates:
        if len(admitted) == want:
            break
        try:
            admitted.append((seed, generate(seed)))
        except AssertionError as exc:
            skipped.append((seed, str(exc)))
    if len(admitted) < want:
        raise RuntimeError(f"only {len(admitted)} of {want} seeds generate from {candidates}; skipped {skipped}")
    return admitted, skipped


def pooled_band_errors(per_seed: list[dict[str, dict]]) -> dict[str, dict]:
    """Q2 pooled over the judged seeds (prereg 5a, option 2): per band, ONE relative error, from each seed's estimate and
    truth weighted by that seed's buying rows: Σ n·estimate / Σ n·truth − 1. Every seed must report every band. Judged on
    this point (the truth is each buyer's EXPECTED order value, not a draw); the per-seed errors are reported beside it."""
    bands = set().union(*(s.keys() for s in per_seed))
    out = {}
    for band in sorted(bands):
        rows = []
        for i, seed in enumerate(per_seed):
            if band not in seed:
                raise KeyError(f"band {band} is missing on judged seed #{i + 1}")
            rows.append(seed[band])
        n = sum(r["n"] for r in rows)
        est = sum(r["n"] * r["estimate"] for r in rows)
        tru = sum(r["n"] * r["truth"] for r in rows)
        out[band] = {"relative_error": est / tru - 1, "n": n, "per_seed": [r["estimate"] / r["truth"] - 1 for r in rows]}
    return out

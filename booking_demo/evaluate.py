"""Run BAR.md (version 2) against a predictor and print every measure with what it rests on.

`python -m booking_demo.evaluate [--seed 42] [--form id|properties|both] [--limit N]` against a local engine that
holds the world of that seed (`booking_demo.load`). Nothing here decides pass or fail silently: each row says which.
"""

from __future__ import annotations

import argparse
import math
from collections import Counter
from statistics import mean

from booking_demo import score
from booking_demo.generator import World
from booking_demo.truth import Request, Venue, accept_probability, extra_probability


class TruthPredictor:
    """The planted truth computed from the rows (not from the key): lets M6 and M8 be tested without an engine."""
    def __init__(self, venues): self.venues = {v["venue_id"]: v for v in venues}
    def accept(self, request, venue):
        return accept_probability(*_truth_objects(request, self.venues[venue["venue"]]))

    def extra(self, request, venue, extra):
        return extra_probability(extra, *_truth_objects(request, self.venues[venue["venue"]]))


def _truth_objects(request: dict, venue: dict) -> tuple[Request, Venue]:
    return (Request(request["buyer_type"], request["event_kind"], request["group_size"], request["city"], request["month"],
                    request["lead_days"], request["budget_per_head"], request["origin"]),
            Venue(venue["venue_id"], venue["city"], venue["type"], venue["capacity_max"], venue["price_per_head"], venue["outdoor"]))


class PopularExtras:
    """The baseline for extras: the extras most often added in the training log, the same for every request."""
    def __init__(self, world: World):
        added, seen = {}, {}
        for row in world.proposal_extras:
            seen[row["extra"]] = seen.get(row["extra"], 0) + 1
            added[row["extra"]] = added.get(row["extra"], 0) + bool(row["added"])
        self.rate = {e: added[e] / seen[e] for e in seen}

    def extra(self, request, venue, extra): return self.rate[extra]


def smoothness(predictor, requests: list[dict], world: World, sample: int = 20) -> tuple[float, float, int]:
    """M6: (largest |P(100) - P(101)| over the candidates of sampled requests, largest one-person step over 10..400, rows)."""
    venues = {v["venue_id"]: v for v in world.venues}
    at_edge, anywhere, rows = 0.0, 0.0, 0
    for r in requests[:sample]:
        for v in [v for v in venues.values() if v["city"] == r["city"] and v["capacity_max"] >= 101]:
            cand = {"venue": v["venue_id"]}
            at_edge = max(at_edge, abs(predictor.accept({**r, "group_size": 100}, cand) - predictor.accept({**r, "group_size": 101}, cand)))
            rows += 1
    for r in requests[:2]:
        for v in [v for v in venues.values() if v["city"] == r["city"]][:3]:
            prev = None
            for size in range(10, min(400, v["capacity_max"]) + 1):
                p = predictor.accept({**r, "group_size": size}, {"venue": v["venue_id"]})
                anywhere = max(anywhere, abs(p - prev) if prev is not None else 0.0)
                prev = p
    return at_edge, anywhere, rows


def rain_gap(predictor, requests: list[dict], world: World) -> tuple[float, int]:
    """M8: |(model's October-minus-January drop) - (the truth's)| for outdoor candidates of Bangalore requests, and how many."""
    venues = {v["venue_id"]: v for v in world.venues}
    truth, gaps = TruthPredictor(world.venues), []
    for r in requests:
        if r["city"] != "Bangalore":
            continue
        for c in r["candidates"]:
            if not venues[c["venue"]]["outdoor"]:
                continue
            wet, dry = {**r, "month": 10}, {**r, "month": 1}
            model_drop = predictor.accept(dry, c) - predictor.accept(wet, c)
            true_drop = truth.accept(dry, c) - truth.accept(wet, c)
            gaps.append(abs(model_drop - true_drop))
    return (mean(gaps), len(gaps)) if gaps else (float("nan"), 0)


def run(world: World, predictors: dict, limit: int | None) -> str:
    key = world.answer_key[:limit] if limit else world.answer_key
    baselines = {k: score.Baselines(world, k) for k in ("B1", "B2", "B3", "B4")}
    lines = [f"# Evaluation: {len(key)} held-out requests, {len(world.venues)} venues", ""]
    best_name = max(("B1", "B2", "B3"), key=lambda k: score.hit_at_3(baselines[k], key)[0])
    base_hit = score.hit_at_3(baselines[best_name], key)[0]
    rare = score.requests_with_rare_best(world, key)
    for name, predictor in {**predictors}.items():
        hit, rnd, n = score.hit_at_3(predictor, key)
        chosen, best, _ = score.regret(predictor, key)
        base_chosen = max(score.regret(baselines[k], key)[0] for k in ("B1", "B2", "B3"))
        rho, nr = score.mean_spearman(predictor, key)
        model_brier, constant, nb = score.brier(predictor, world, key)
        hit_rare, rnd_rare, nrare = score.hit_at_3(predictor, rare)
        base_rare = max(score.hit_at_3(baselines[k], rare)[0] for k in ("B1", "B2", "B3"))
        new_pairs = [(predictor.accept(r, c), c["p"]) for r in key for c in r["candidates"] if c["is_new"]]
        new_rho = score.spearman([a for a, _ in new_pairs], [b for _, b in new_pairs]) if len(new_pairs) > 2 else float("nan")
        new_n = len(new_pairs)
        new_lo, new_hi = score.bootstrap_spearman(new_pairs) if new_n > 2 else (float("nan"), float("nan"))
        extras_hit, extras_n = score.extras_precision_at_3(predictor, key)
        extras_base = score.extras_precision_at_3(PopularExtras(world), key)[0]
        edge, step, rows = smoothness(predictor, key, world)
        gap, ngap = rain_gap(predictor, key, world)
        lines += [f"## Predictor: {name}", "",
                  f"- M1 hit@3 {hit:.3f} (best baseline {best_name} {base_hit:.3f}, random {rnd:.3f}; {n} requests); "
                  f"bar: >= baseline + 0.10 and >= random + 0.10 -> {'PASS' if hit >= base_hit + .10 and hit >= rnd + .10 else 'MISS'}",
                  f"- M1b first choice's truth P {chosen:.3f} (best baseline {base_chosen:.3f}, best possible {best:.3f}); closes "
                  f"{score.closure(chosen, base_chosen, best):.0%} of the gap; bar: >= 50% -> "
                  f"{'PASS' if score.closure(chosen, base_chosen, best) >= .5 else 'MISS'}",
                  f"- M2 mean Spearman {rho:.3f} over {nr} requests with >= 3 candidates",
                  f"- M3 Brier {model_brier:.4f} against the constant rate {constant:.4f} ({nb} held-out proposals) -> "
                  f"{'PASS' if model_brier < constant else 'MISS'}",
                  f"- M4 rarely proposed venues: hit@3 {hit_rare:.3f} (best baseline {base_rare:.3f}, random {rnd_rare:.3f}; {nrare} requests)"
                  + ("; fewer than 30, not enough to judge" if nrare < 30 else ""),
                  f"- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over {new_n} (request, new venue) pairs: "
                  f"{new_rho:.3f} (95 % interval {new_lo:.3f} to {new_hi:.3f}); bar (b) >= 0.5 over the three check seeds together",
                  f"- M9 extras precision@3 {extras_hit:.2f} of 3 over {extras_n} requests (most-popular-extras baseline {extras_base:.2f}); bar: +0.5",
                  f"- M6 P at 100 vs 101 people: largest step {edge:.4f} (bar 0.02), largest one-person step {step:.4f} (bar 0.05); {rows} candidate rows",
                  f"- M7 rating: largest gap between terciles in (model - truth) {score.rating_residual_gap(predictor, world, key):.4f} (bar 0.02)",
                  f"- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: {gap:.3f} over {ngap} (bar 0.07)", ""]
    return "\n".join(lines)


def main() -> None:
    from booking_demo.aito_predictor import AitoPredictor, AutoPredictor, MeanPredictor
    from booking_demo.service import MIN_SUPPORT
    from booking_demo.generator import generate
    from src.aito_client import AitoClient
    from src.config import load_config
    from booking_demo.load import require_local

    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--form", choices=["id", "properties", "mean", "auto", "all"], default="all")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    config = load_config(use_dotenv=False)
    require_local(config.aito_api_url)
    world = generate(seed=args.seed)
    client = AitoClient(config)
    by_id, by_properties = AitoPredictor(client, world.venues, "id"), AitoPredictor(client, world.venues, "properties")
    counts = Counter(p["venue"] for p in world.proposals)
    available = {"id": by_id, "properties": by_properties, "mean": MeanPredictor(by_id, by_properties),
                 "auto": AutoPredictor(by_id, by_properties, counts, MIN_SUPPORT)}
    chosen = list(available) if args.form == "all" else [args.form]
    print(run(world, {f: available[f] for f in chosen}, args.limit))


if __name__ == "__main__":
    main()

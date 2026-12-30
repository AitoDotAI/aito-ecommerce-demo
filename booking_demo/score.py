"""Score a predictor against the booking world's answer key, as BAR.md (version 2) says.

A predictor is any object with `accept(request, venue) -> float` and `extra(request, venue, extra) -> float`;
the Aito one is in `aito_predictor.py`, the baselines and the oracle are here, so the scorer itself is tested.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from statistics import mean

from booking_demo.generator import World
from booking_demo.truth import EXTRAS


def spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2
            i = j + 1
        return out
    rx, ry = ranks(xs), ranks(ys)
    mx, my = mean(rx), mean(ry)
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return float("nan") if sx == 0 or sy == 0 else sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy)


class Oracle:
    """The planted truth itself: every measure must read 'perfect'. Used to test the scorer."""
    def accept(self, request, venue): return venue["p"]
    def extra(self, request, venue, extra): return venue["extras"][extra]


class Baselines:
    """B1 most proposed, B2 most accepted, B3 cheapest that fits, B4 shrunk acceptance rate. Fitted on the training log only."""
    def __init__(self, world: World, kind: str):
        proposed = Counter(p["venue"] for p in world.proposals)
        accepted = Counter(p["venue"] for p in world.proposals if p["accepted"])
        self.price = {v["venue_id"]: v["price_per_head"] for v in world.venues}
        self.kind = kind
        self.value = {"B1": {v: proposed[v] for v in self.price}, "B2": {v: accepted[v] for v in self.price},
                      "B3": {v: -self.price[v] for v in self.price},
                      "B4": {v: (accepted[v] + 1) / (proposed[v] + 4) for v in self.price}}[kind]

    def accept(self, request, venue): return self.value[venue["venue"]]
    def extra(self, request, venue, extra): raise NotImplementedError("baselines do not rank extras")


def _first(predictor, request, candidates) -> dict:
    return max(candidates, key=lambda c: (predictor.accept(request, c), -ord(c["venue"][-1])))


def hit_at_3(predictor, requests: list[dict], seed: int = 0) -> tuple[float, float, int]:
    """(model hit@3, what a random order gets, requests): the planted best candidate is in the predictor's top 3."""
    hits, random_hits, n = [], [], 0
    for r in requests:
        cands = r["candidates"]
        if len(cands) < 2:
            continue
        best = max(cands, key=lambda c: c["p"])["venue"]
        top3 = [c["venue"] for c in sorted(cands, key=lambda c: -predictor.accept(r, c))[:3]]
        hits.append(best in top3)
        random_hits.append(min(1.0, 3 / len(cands)))
        n += 1
    return (mean(hits), mean(random_hits), n) if n else (float("nan"), float("nan"), 0)


def regret(predictor, requests: list[dict]) -> tuple[float, float, int]:
    """(mean truth P of the first choice, the best possible, requests)."""
    chosen, best, n = [], [], 0
    for r in requests:
        if len(r["candidates"]) < 2:
            continue
        pick = max(r["candidates"], key=lambda c: predictor.accept(r, c))
        chosen.append(pick["p"])
        best.append(max(c["p"] for c in r["candidates"]))
        n += 1
    return mean(chosen), mean(best), n


def closure(model: float, baseline: float, best: float) -> float:
    """The share of the gap between the best baseline and the best possible that the model closes."""
    return (model - baseline) / (best - baseline) if best > baseline else float("nan")


def mean_spearman(predictor, requests: list[dict]) -> tuple[float, int]:
    values = [spearman([predictor.accept(r, c) for c in r["candidates"]], [c["p"] for c in r["candidates"]])
              for r in requests if len(r["candidates"]) >= 3]
    values = [v for v in values if not math.isnan(v)]
    return (mean(values), len(values)) if values else (float("nan"), 0)


def brier(predictor, world: World, requests: list[dict]) -> tuple[float, float, int]:
    """(Brier of the predictor, Brier of the constant training rate, held-out logged proposals)."""
    by_request = {r["request_id"]: r for r in requests}
    rate = mean(p["accepted"] for p in world.proposals)
    errors, constant = [], []
    for p in world.heldout_proposals:
        r = by_request.get(p["request_id"])
        if r is None:
            continue
        venue = next(c for c in r["candidates"] if c["venue"] == p["venue"])
        errors.append((predictor.accept(r, venue) - p["accepted"]) ** 2)
        constant.append((rate - p["accepted"]) ** 2)
    return mean(errors), mean(constant), len(errors)


def rare_venues(world: World) -> set[str]:
    """The bottom quartile of venues by training proposals (the new ones included)."""
    counts = Counter(p["venue"] for p in world.proposals)
    ranked = sorted((v["venue_id"] for v in world.venues), key=lambda v: (counts[v], v))
    return set(ranked[: len(ranked) // 4])


def requests_with_rare_best(world: World, requests: list[dict]) -> list[dict]:
    rare = rare_venues(world)
    return [r for r in requests if len(r["candidates"]) >= 2 and max(r["candidates"], key=lambda c: c["p"])["venue"] in rare]


def extras_precision_at_3(predictor, requests: list[dict], seed: int = 0) -> tuple[float, int]:
    """Mean number (of 3) of the truth's top-3 extras that are in the predictor's top 3, per (request, planted-best venue)."""
    shared = []
    for r in requests:
        if not r["candidates"]:
            continue
        venue = max(r["candidates"], key=lambda c: c["p"])
        truth = sorted(EXTRAS, key=lambda e: -venue["extras"][e])[:3]
        guess = sorted(EXTRAS, key=lambda e: -predictor.extra(r, venue, e))[:3]
        shared.append(len(set(truth) & set(guess)))
    return mean(shared), len(shared)


def rating_residual_gap(predictor, world: World, requests: list[dict]) -> float:
    """M7: the largest difference between rating terciles in the mean (model P - truth P). 0 means rating adds nothing."""
    rating = {v["venue_id"]: v["rating"] for v in world.venues}
    groups: dict[int, list[float]] = {0: [], 1: [], 2: []}
    for r in requests:
        for c in r["candidates"]:
            groups[min(2, int((rating[c["venue"]] - 3.4) / 0.5))].append(predictor.accept(r, c) - c["p"])
    means = [mean(g) for g in groups.values() if g]
    return max(means) - min(means)


def bootstrap_interval(values: list[float], seed: int = 0, rounds: int = 1000) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(rounds))
    return means[int(0.025 * rounds)], means[int(0.975 * rounds)]


def bootstrap_spearman(pairs: list[tuple[float, float]], seed: int = 0, rounds: int = 300) -> tuple[float, float]:
    """A 95 % interval of the rank correlation of (model, truth) pairs, resampling the pairs."""
    rng = random.Random(seed)
    values = sorted(v for v in (spearman(*zip(*rng.choices(pairs, k=len(pairs)))) for _ in range(rounds)) if not math.isnan(v))
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]

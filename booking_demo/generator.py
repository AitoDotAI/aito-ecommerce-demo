"""Generate the booking world: fictional venues, requests, a biased proposal log, outcomes and an answer key.

Deterministic for a seed. The outcomes are drawn from `truth.py`; the answer key keeps the truth for every fitting
candidate of a held-out request, so a ranking is scored on all candidates, not only the ones the earlier rule proposed.
"""

from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass, field

from booking_demo.crossed import crossed_accept, crossed_extra
from booking_demo.bands import capacity_band, fill_band, lead_band, price_band, price_vs_budget, size_band
from booking_demo.truth import (BUYER_TYPES, EVENT_KINDS, EXTRAS, RAINY_MONTHS, VENUE_TYPES, Request, Venue,
                                accept_probability, extra_probability, rainy)

CITIES = list(RAINY_MONTHS)
COUNTRY = {"Bangalore": "IN", "Mumbai": "IN", "Delhi": "IN", "Goa": "IN", "Chennai": "IN", "Singapore": "SG", "Dubai": "AE", "Lisbon": "PT"}
# Invented names: a first word and a kind of place, no real property.
FIRST = ["Alder", "Brindle", "Calloway", "Dunmore", "Eskin", "Farrow", "Garnet", "Hollin", "Ivory", "Juniper", "Kestrel", "Linden",
         "Marlow", "Norden", "Oriel", "Pelham", "Quillon", "Rowan", "Sable", "Thorne", "Umber", "Vesper", "Wren", "Yarrow"]
KIND = {"city_hotel": "House", "conference_centre": "Centre", "resort": "Retreat", "heritage_palace": "Court", "business_campus": "Campus"}
CAPACITY = {"city_hotel": (60, 350), "conference_centre": (200, 900), "resort": (80, 450), "heritage_palace": (60, 300), "business_campus": (50, 400)}
PRICE = {"city_hotel": 95, "conference_centre": 80, "resort": 150, "heritage_palace": 170, "business_campus": 70}
CITY_PRICE = {"Singapore": 1.5, "Dubai": 1.35, "Lisbon": 1.2, "Mumbai": 1.05, "Delhi": 1.0, "Bangalore": 0.95, "Goa": 1.0, "Chennai": 0.85}
VENUES_PER_CITY, NEW_VENUES = 8, 6
HELD_OUT_SHARE = 0.2


@dataclass
class World:
    venues: list[dict]
    extras: list[dict]
    proposals: list[dict]                 # training requests
    proposal_extras: list[dict]
    heldout_proposals: list[dict]         # logged outcomes of the held-out requests, never loaded into Aito
    answer_key: list[dict]                # the truth for every fitting candidate and extra of a held-out request
    heldout_without_proposals: set = field(default_factory=set)


def _venues(rng: random.Random) -> tuple[list[dict], dict[str, float]]:
    venues, popularity = [], {}
    names = [f"{a} {KIND[t]}" for a in FIRST for t in VENUE_TYPES]
    rng.shuffle(names)
    n = 0
    for city in CITIES:
        for i in range(VENUES_PER_CITY):
            vtype = VENUE_TYPES[(i + rng.randrange(2)) % len(VENUE_TYPES)] if i >= 5 else VENUE_TYPES[i % len(VENUE_TYPES)]
            low, high = CAPACITY[vtype]
            outdoor = vtype in ("resort", "heritage_palace") and rng.random() < 0.7
            price = round(PRICE[vtype] * CITY_PRICE[city] * rng.uniform(0.8, 1.25))
            venue_id = f"v{n + 1:03d}"
            venues.append({
                "venue_id": venue_id, "name": f"{names[n]} {city}", "city": city, "country": COUNTRY[city], "type": vtype,
                "capacity_max": rng.randint(low, high), "price_per_head": price, "outdoor": outdoor,
                "rating": round(rng.uniform(3.4, 4.9), 1),   # independent of every outcome: the null the demo must not find
                "is_new": False})
            venues[-1]["price_band"] = price_band(price)
            venues[-1]["capacity_band"] = capacity_band(venues[-1]["capacity_max"])
            popularity[venue_id] = math.exp(rng.gauss(0, 1.0))
            n += 1
    for venue in rng.sample(venues, NEW_VENUES):
        venue["is_new"] = True
    return venues, popularity


def _venue(row: dict) -> Venue:
    return Venue(row["venue_id"], row["city"], row["type"], row["capacity_max"], row["price_per_head"], row["outdoor"])


def _requests(rng: random.Random, n: int) -> list[dict]:
    rows = []
    for i in range(n):
        city = rng.choices(CITIES, weights=[3, 3, 2, 2, 1, 2, 1, 1])[0]
        kind = rng.choice(EVENT_KINDS)
        size = max(10, min(400, round(math.exp(rng.gauss(4.2, 0.7)))))
        base = {"conference": 105, "workshop": 85, "incentive": 150, "offsite": 120}[kind] * CITY_PRICE[city]
        rows.append({"request_id": f"r{i + 1:05d}", "buyer_type": rng.choice(BUYER_TYPES), "event_kind": kind, "group_size": size,
                     "city": city, "month": rng.randint(1, 12), "lead_days": min(300, round(rng.expovariate(1 / 70)) + 7),
                     "budget_per_head": round(base * rng.uniform(0.7, 1.4)), "origin": rng.choice(["domestic", "domestic", "international"])})
    return rows


def _is_held_out(request_id: str) -> bool:
    return zlib.crc32(request_id.encode()) % 100 < HELD_OUT_SHARE * 100


def _request(row: dict) -> Request:
    return Request(row["buyer_type"], row["event_kind"], row["group_size"], row["city"], row["month"], row["lead_days"],
                   row["budget_per_head"], row["origin"])


def _proposal(row: dict, venue: dict, n: int, accepted: bool) -> dict:
    weather = "rainy" if rainy(row["city"], row["month"]) else "dry"
    return {"proposal_id": f"p{n:06d}", "request_id": row["request_id"], "venue": venue["venue_id"], "buyer_type": row["buyer_type"],
            "event_kind": row["event_kind"], "group_size": row["group_size"], "city": row["city"], "month": f"{row['month']:02d}",
            "weather": weather, "origin": row["origin"], "size_band": size_band(row["group_size"]), "lead_band": lead_band(row["lead_days"]),
            "price_vs_budget": price_vs_budget(venue["price_per_head"], row["budget_per_head"]),
            "fill_band": fill_band(row["group_size"], venue["capacity_max"]),
            "outdoor_weather": ("outdoor-" + weather) if venue["outdoor"] else "indoor", "accepted": accepted,
            # Crossed keys: Aito adds evidence column by column, so an effect that depends on two columns at once
            # (a venue type suits one kind of event, an association minds the price more) needs them as one value.
            "venue_type": venue["type"], **crossed_accept(row["event_kind"], venue["type"], venue["venue_id"], row["buyer_type"],
                                                         price_vs_budget(venue["price_per_head"], row["budget_per_head"]),
                                                         lead_band(row["lead_days"]))}


def generate(seed: int = 42, n_requests: int = 6000) -> World:
    rng = random.Random(seed)
    venues, popularity = _venues(rng)
    by_city: dict[str, list[dict]] = {}
    for venue in venues:
        by_city.setdefault(venue["city"], []).append(venue)
    proposals, held_out, extras_rows, key = [], [], [], []
    without: set = set()
    counter = 0
    for row in _requests(rng, n_requests):
        request = _request(row)
        fitting = [v for v in by_city[row["city"]] if v["capacity_max"] >= row["group_size"]]
        if not fitting:
            continue
        # The earlier rule: popular and cheap venues first, one to three of them, never a newly listed one.
        pool = [v for v in fitting if not v["is_new"]]
        weights = [popularity[v["venue_id"]] * math.exp(-1.2 * math.log(v["price_per_head"] / row["budget_per_head"])) for v in pool]
        chosen = []
        for _ in range(min(len(pool), rng.choices([1, 2, 3], weights=[3, 4.5, 2.5])[0])):
            pick = rng.choices(range(len(pool)), weights=weights)[0]
            chosen.append(pool.pop(pick))
            weights.pop(pick)
        held = _is_held_out(row["request_id"])
        if held:
            key.append(_answer(row, request, fitting))
            if not chosen:
                without.add(row["request_id"])
        for venue in chosen:
            counter += 1
            truth = accept_probability(request, _venue(venue))
            proposal = _proposal(row, venue, counter, rng.random() < truth)
            if held:
                proposal["p_true"] = truth   # only in the held-out log, which is never loaded into Aito
            (held_out if held else proposals).append(proposal)
            if proposal["accepted"] and not held:
                extras_rows += _extras(rng, proposal, request, venue)
    # Newly listed venues have a handful of proposals, outside the rule (a sales rep trying them out).
    for venue in (v for v in venues if v["is_new"]):
        for row in rng.sample([r for r in _requests(random.Random(seed + 1), 400) if r["city"] == venue["city"]
                               and r["group_size"] <= venue["capacity_max"] and not _is_held_out(r["request_id"])], rng.randint(1, 5)):
            counter += 1
            row = {**row, "request_id": f"n{counter:05d}"}
            if _is_held_out(row["request_id"]):
                continue
            request = _request(row)
            accepted = rng.random() < accept_probability(request, _venue(venue))
            proposal = _proposal(row, venue, counter, accepted)
            proposals.append(proposal)
            if accepted:
                extras_rows += _extras(rng, proposal, request, venue)
    return World(venues, [{"extra_id": e} for e in EXTRAS], proposals, extras_rows, held_out, key, without)


def _extras(rng: random.Random, proposal: dict, request: Request, venue: dict) -> list[dict]:
    truth_venue = _venue(venue)
    return [{"proposal_id": proposal["proposal_id"], "extra": e, "event_kind": proposal["event_kind"], "buyer_type": proposal["buyer_type"],
             "size_band": proposal["size_band"], "origin": proposal["origin"], "venue_type": venue["type"],
             "outdoor_weather": proposal["outdoor_weather"], "lead_band": proposal["lead_band"],
             **crossed_extra(e, proposal["event_kind"], proposal["buyer_type"], proposal["size_band"], proposal["origin"], venue["type"],
                             proposal["outdoor_weather"], proposal["lead_band"]),
             "added": rng.random() < extra_probability(e, request, truth_venue)} for e in EXTRAS]


def _answer(row: dict, request: Request, fitting: list[dict]) -> dict:
    return {**row, "candidates": [{"venue": v["venue_id"], "capacity_max": v["capacity_max"], "is_new": v["is_new"],
                                   "p": accept_probability(request, _venue(v)),
                                   "extras": {e: extra_probability(e, request, _venue(v)) for e in EXTRAS}} for v in fitting]}

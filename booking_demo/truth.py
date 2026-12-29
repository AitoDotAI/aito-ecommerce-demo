"""The booking world's truth: how likely a buyer is to accept a venue, and to add an extra.

Closed-form on purpose: the generator draws outcomes from these probabilities, and the evaluation scores Aito's
ranking against them. Every term is a named, planted pattern (ADR 0066). Nothing here is learned.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

EVENT_KINDS = ["conference", "workshop", "incentive", "offsite"]
BUYER_TYPES = ["corporate", "association", "agency"]
VENUE_TYPES = ["city_hotel", "conference_centre", "resort", "heritage_palace", "business_campus"]

# Rainy months by city (a small climate table; the rule that uses it is general, not per city).
RAINY_MONTHS = {
    "Bangalore": {6, 7, 8, 9, 10, 11}, "Mumbai": {6, 7, 8, 9}, "Delhi": {7, 8, 9}, "Goa": {6, 7, 8, 9},
    "Chennai": {10, 11, 12}, "Singapore": {11, 12, 1}, "Dubai": set(), "Lisbon": {11, 12, 1, 2},
}

# Venue type x event kind: how well the kind of place suits the kind of event.
AFFINITY = {
    "conference": {"conference_centre": 1.0, "city_hotel": 0.4, "business_campus": 0.3, "resort": -0.3, "heritage_palace": -0.4},
    "workshop": {"business_campus": 0.8, "city_hotel": 0.3, "conference_centre": 0.2, "resort": -0.2, "heritage_palace": 0.0},
    "incentive": {"resort": 1.1, "heritage_palace": 0.7, "city_hotel": 0.0, "conference_centre": -0.8, "business_campus": -0.9},
    "offsite": {"resort": 0.6, "heritage_palace": 0.4, "business_campus": 0.2, "city_hotel": 0.0, "conference_centre": -0.5},
}
INTERCEPT = -0.55


@dataclass(frozen=True)
class Venue:
    venue_id: str
    city: str
    type: str
    capacity_max: int
    price_per_head: int
    outdoor: bool          # its main space is outdoors (a garden, a lawn). There is no rating here: it changes nothing.


@dataclass(frozen=True)
class Request:
    buyer_type: str
    event_kind: str
    group_size: int
    city: str
    month: int
    lead_days: int
    budget_per_head: int
    origin: str            # "domestic" or "international": where the buyer's people come from


def rainy(city: str, month: int) -> bool:
    return month in RAINY_MONTHS[city]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def accept_probability(request: Request, venue: Venue) -> float:
    """P(the buyer accepts a proposal of `venue` for `request`)."""
    if request.group_size > venue.capacity_max:
        return 0.02   # not zero: a buyer can still split the group, but nobody proposes it
    fill = request.group_size / venue.capacity_max
    score = INTERCEPT - 6.0 * (fill - 0.6) ** 2
    gap = math.log(venue.price_per_head / request.budget_per_head)
    sensitivity = 4.5 if request.buyer_type == "association" else 3.0
    score += -sensitivity * gap if gap > 0 else -0.5 * gap
    score += AFFINITY[request.event_kind][venue.type]
    if venue.outdoor and rainy(request.city, request.month):
        score += -1.6
    if request.lead_days < 30:
        score += -1.0 if venue.type == "resort" else -0.4
    return _sigmoid(score)


EXTRAS = ["av_equipment", "breakout_rooms", "gala_dinner", "airport_transfer", "team_activity",
          "city_tour", "accommodation_block", "welcome_drinks", "photographer", "welcome_flowers"]
BASE = {"av_equipment": -1.0, "breakout_rooms": -1.2, "gala_dinner": -1.5, "airport_transfer": -1.0, "team_activity": -1.2,
        "city_tour": -1.3, "accommodation_block": -0.5, "welcome_drinks": -0.8, "photographer": -1.8, "welcome_flowers": -1.0}


def extra_probability(extra: str, request: Request, venue: Venue) -> float:
    """P(the buyer adds `extra` to an accepted proposal). `welcome_flowers` is the decoy: one rate for everyone."""
    score = BASE[extra]
    size = request.group_size
    big = _sigmoid((size - 50) / 15)
    if extra == "av_equipment":
        score += 1.8 * big * (request.event_kind == "conference") - (1.5 if venue.type == "conference_centre" else 0.0)
    elif extra == "breakout_rooms":
        score += 1.6 * (request.event_kind == "workshop") + 0.6 * _sigmoid((size - 100) / 20)
    elif extra == "gala_dinner":
        score += 2.0 * (request.event_kind == "incentive") + 0.8 * (request.event_kind == "conference" and request.buyer_type == "association")
    elif extra == "airport_transfer":
        score += 1.8 * (request.origin == "international") + 0.5 * _sigmoid((size - 100) / 20)
    elif extra == "team_activity":
        score += 1.5 * (request.event_kind in ("offsite", "incentive"))
        score += -1.5 if venue.outdoor and rainy(request.city, request.month) else 0.0
    elif extra == "city_tour":
        score += 1.2 * (request.origin == "international" and request.event_kind == "incentive")
    elif extra == "accommodation_block":
        score += 1.0 * (request.lead_days > 60)
    elif extra == "welcome_drinks":
        score += 0.5 * (request.buyer_type == "association")
    elif extra == "photographer":
        score += 0.8 * _sigmoid((size - 150) / 30) * (request.event_kind == "conference")
    return _sigmoid(score)

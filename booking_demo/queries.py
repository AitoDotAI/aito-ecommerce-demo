"""The Aito queries of the booking demo (ADR 0066). Bodies only: nothing here sends anything.

Capacity is a filter on the real number. Everything Aito conditions on is a band, and a size that sits near a band edge
asks the two nearest bands and blends them by distance to the band centres, so 100 and 101 people do not jump.
"""

from __future__ import annotations

import math

from booking_demo.bands import lead_band, price_band, price_vs_budget
from booking_demo.crossed import crossed_accept, crossed_extra
from booking_demo.truth import EXTRAS

# Band centres on a log axis for the bands of the group size (and the `fill` ratio's own), used for blending.
SIZE_CENTRES = [("<10", 7), ("10-24", 16), ("25-49", 35), ("50-99", 70), ("100-199", 140), ("200+", 280)]


def candidates_query(city: str, group_size: int) -> dict:
    """Venues of the city that hold the group: a hard filter on the real capacity, never a band."""
    return {"from": "venues", "where": {"city": city, "capacity_max": {"$gte": group_size}}, "limit": 100}


def request_features(request: dict, venue: dict) -> dict:
    """What the proposal row would say about this request and venue: the where of a `_predict` (without the venue itself)."""
    weather = request["weather"]
    return {"buyer_type": request["buyer_type"], "event_kind": request["event_kind"], "city": request["city"],
            "month": f"{request['month']:02d}", "weather": weather, "origin": request["origin"],
            "lead_band": lead_band(request["lead_days"]),
            "price_vs_budget": price_vs_budget(venue["price_per_head"], request["budget_per_head"]),
            "outdoor_weather": ("outdoor-" + weather) if venue["outdoor"] else "indoor"}


def blend_weights(group_size: int) -> list[tuple[str, float]]:
    """The size bands to ask and their weights: the nearest two band centres, by distance on a log axis."""
    log = math.log(group_size)
    centres = [(label, math.log(c)) for label, c in SIZE_CENTRES]
    if log <= centres[0][1]:
        return [(centres[0][0], 1.0)]
    if log >= centres[-1][1]:
        return [(centres[-1][0], 1.0)]
    for (la, ca), (lb, cb) in zip(centres, centres[1:]):
        if ca <= log <= cb:
            wb = (log - ca) / (cb - ca)
            return [(la, 1 - wb), (lb, wb)]
    raise AssertionError(group_size)


FILL_CENTRES = [("<30%", 0.15), ("30-59%", 0.45), ("60-84%", 0.725), ("85%+", 0.95)]


def blend_fill(ratio: float) -> list[tuple[str, float]]:
    """The fill bands to ask (group size over capacity) and their weights: linear between the two nearest band centres."""
    if ratio <= FILL_CENTRES[0][1]:
        return [(FILL_CENTRES[0][0], 1.0)]
    if ratio >= FILL_CENTRES[-1][1]:
        return [(FILL_CENTRES[-1][0], 1.0)]
    for (la, ca), (lb, cb) in zip(FILL_CENTRES, FILL_CENTRES[1:]):
        if ca <= ratio <= cb:
            wb = (ratio - ca) / (cb - ca)
            return [(la, 1 - wb), (lb, wb)]
    raise AssertionError(ratio)


def venue_where(form: str, venue: dict) -> dict:
    """The venue part of the where: (a) by id, or (b) by the venue's own properties through the link."""
    if form == "id":
        return {"venue": venue["venue_id"]}
    if form == "properties":
        return {"venue.type": venue["type"], "venue.price_band": price_band(venue["price_per_head"]),
                "venue.capacity_band": venue["capacity_band"], "venue.outdoor": venue["outdoor"]}
    raise ValueError(f"unknown venue form {form!r}")


def accept_queries(request: dict, venue: dict, form: str) -> list[tuple[float, dict]]:
    """(weight, `_predict` body) to ask for one candidate: one per blended size band and fill band (at most four)."""
    out = []
    for size_label, size_weight in blend_weights(request["group_size"]):
        for fill_label, fill_weight in blend_fill(request["group_size"] / venue["capacity_max"]):
            where = {**request_features(request, venue), **venue_where(form, venue), "size_band": size_label, "fill_band": fill_label,
                     **crossed_accept(request["event_kind"], venue["type"], venue["venue_id"], request["buyer_type"],
                                      price_vs_budget(venue["price_per_head"], request["budget_per_head"]), lead_band(request["lead_days"]))}
            if form == "properties":
                del where["kind_venue"]   # the venue's own id is not used by this form
            else:
                where = {k: v for k, v in where.items() if k not in ("kind_type", "lead_type")}
            out.append((size_weight * fill_weight, {"from": "proposals", "where": where, "predict": "accepted", "select": ["$p", "feature", "$why"]}))
    return out


def extra_queries(request: dict, venue: dict) -> dict[str, list[tuple[float, dict]]]:
    """Per extra, its (weight, `_predict` body) list, blended over size bands the same way."""
    out: dict[str, list[tuple[float, dict]]] = {}
    for extra in EXTRAS:
        out[extra] = [(weight, {"from": "proposal_extras", "predict": "added", "select": ["$p", "feature", "$why"],
                                "where": {"extra": extra, **crossed_extra(
                                    extra, request["event_kind"], request["buyer_type"], size_label, request["origin"], venue["type"],
                                    request_features(request, venue)["outdoor_weather"], lead_band(request["lead_days"]))}})
                      for size_label, weight in blend_weights(request["group_size"])]
    return out


def probability_of_true(hits: list[dict]) -> float:
    """P(true) from a Boolean `_predict`'s hits; a missing `true` hit is a mistake, not a zero."""
    for hit in hits:
        if hit["feature"] is True:
            return float(hit["$p"])
    raise ValueError(f"no `true` hit in {hits!r}")

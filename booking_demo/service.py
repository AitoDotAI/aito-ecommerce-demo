"""The booking page's two answers: venues to propose, and extras to add (ADR 0066).

Candidates come from a hard filter on the real capacity; each is asked in one `_batch` of `_predict`s, never `_recommend`.
A venue with at least MIN_SUPPORT similar proposals is asked by its id; one with less by its own properties through the
link, and the page says which. Anything resting on fewer than MIN_SUPPORT similar proposals is not ranked.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from booking_demo.aito_predictor import with_weather
from booking_demo.queries import accept_queries, candidates_query, extra_queries, probability_of_true, venue_where
from src.why_processor import process_why

MIN_SUPPORT = 30
MIN_LIFT = 1.15

PHRASES = {
    "event_kind": lambda v: f"it is a {v} event", "buyer_type": lambda v: f"the buyer is a {v}",
    "price_vs_budget": lambda v: f"the price is {v} of the budget", "fill_band": lambda v: f"the group fills {v} of the venue",
    "outdoor_weather": lambda v: {"indoor": "the venue is indoors"}.get(v, f"it is an {v.replace('-', ' venue in the ')} season"),
    "venue.type": lambda v: f"the venue is a {v.replace('_', ' ')}", "venue.outdoor": lambda v: "the venue is outdoors" if v == "true" else "the venue is indoors",
    "venue.price_band": lambda v: f"the venue costs {v} per head", "venue.capacity_band": lambda v: f"the venue holds {v}",
    "venue": lambda v: "this venue's own history", "lead_band": lambda v: f"the lead time is {v} days", "origin": lambda v: f"the guests come {v}ly".replace("domesticly", "from home"),
    "size_band": lambda v: f"the group is {v} people", "weather": lambda v: f"it is the {v} season", "city": lambda v: f"the city is {v}",
    "month": lambda v: f"the month is {v}", "venue_type": lambda v: f"the venue is a {v.replace('_', ' ')}", "extra": lambda v: v.replace("_", " "),
}


def reasons(hit: dict, limit: int = 3) -> list[dict]:
    """The strongest lifts behind a `true` hit, in words, each with its lift."""
    explained = process_why(hit.get("$why"), True, actual_p=hit.get("$p"))
    if not explained:
        return []
    out = []
    for lift in explained["lifts"]:
        if 1 / MIN_LIFT < lift["lift"] < MIN_LIFT:
            continue
        if {p["field"] for p in lift["propositions"]} == {"extra"}:
            continue   # the extra's own base rate says nothing about this request
        parts = [PHRASES.get(p["field"], lambda v, f=p["field"]: f"{f} is {v}")(p["value"]) for p in lift["propositions"]]
        if parts:
            out.append({"text": " and ".join(parts), "lift": round(lift["lift"], 2)})
    return out[:limit]


@dataclass
class Answer:
    venue_id: str
    name: str
    p: float
    support: int
    form: str
    reasons: list[dict] = field(default_factory=list)


def _ask(client, queries: list[tuple[float, dict]], table: str, support_where: dict) -> tuple[float, int, list[dict]]:
    """(P, support, reasons). Support counts the past rows the answer stands on: those that match `support_where`, the
    venue (or the extra) and not every feature at once, which would count almost nothing for any request."""
    results = client.batch([q for _, q in queries] + [{"from": table, "where": support_where, "limit": 0}])
    p = sum(w * probability_of_true(r["hits"]) for (w, _), r in zip(queries, results))
    hit = next(h for h in results[0]["hits"] if h["feature"] is True)
    return p, int(results[-1]["total"]), reasons(hit)


def venues_for(client, request: dict) -> dict:
    """Ranked venues, a not-enough-history list, and how many the capacity filter removed."""
    request = with_weather(request)
    found = client.batch([candidates_query(request["city"], request["group_size"]), {"from": "venues", "where": {"city": request["city"]}, "limit": 0}])
    candidates = found[0]["hits"]
    ranked, thin = [], []
    for venue in candidates:
        by_id = _ask(client, accept_queries(request, venue, "id"), "proposals", venue_where("id", venue))
        form, (p, support, why) = ("id", by_id) if by_id[1] >= MIN_SUPPORT else (
            "properties", _ask(client, accept_queries(request, venue, "properties"), "proposals", venue_where("properties", venue)))
        answer = Answer(venue["venue_id"], venue["name"], round(p, 3), support, form, why)
        (ranked if support >= MIN_SUPPORT else thin).append(answer)
    ranked.sort(key=lambda a: -a.p)
    return {"ranked": [a.__dict__ for a in ranked], "not_enough_history": [{"venue_id": a.venue_id, "name": a.name, "support": a.support} for a in thin],
            "in_city": found[1]["total"], "fit": len(candidates)}


def extras_for(client, request: dict, venue: dict) -> dict:
    """Extras to add for one venue, strongest first; the ones the data does not support are listed apart."""
    request = with_weather(request)
    shown, thin = [], []
    for extra, queries in extra_queries(request, venue).items():
        where = {"extra": extra, "event_kind": request["event_kind"], "venue_type": venue["type"]}
        p, support, why = _ask(client, queries, "proposal_extras", where)
        (shown if support >= MIN_SUPPORT else thin).append({"extra": extra, "p": round(p, 3), "support": support, "reasons": why})
    shown.sort(key=lambda e: -e["p"])
    return {"extras": shown, "not_enough_history": [e["extra"] for e in thin]}

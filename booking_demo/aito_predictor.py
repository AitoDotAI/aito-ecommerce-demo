"""The Aito-backed predictor: one `_predict` per candidate (and per blended size band), sent together in one `_batch`.

`_recommend` under a condition is not used: it ranks items with much history too low (td-20261227135637707956).
"""

from __future__ import annotations

import json

from booking_demo.queries import accept_queries, extra_queries, probability_of_true
from booking_demo.truth import rainy


def with_weather(request: dict) -> dict:
    """The request as the queries read it: the weather of its city and month (the rain rule's input)."""
    return {**request, "weather": "rainy" if rainy(request["city"], request["month"]) else "dry"}


class AitoPredictor:
    """`form` is "id" (the venue's id) or "properties" (the venue's own type, price and capacity band, through the link)."""

    def __init__(self, client, venues: list[dict], form: str):
        self.client, self.form = client, form
        self.venues = {v["venue_id"]: v for v in venues}
        self.cache: dict[str, float] = {}

    def _blend(self, queries: list[tuple[float, dict]]) -> float:
        key = json.dumps(queries, sort_keys=True)
        if key not in self.cache:
            self.cache[key] = self._ask(queries)
        return self.cache[key]

    def _ask(self, queries: list[tuple[float, dict]]) -> float:
        results = self.client.batch([q for _, q in queries])
        return sum(weight * probability_of_true(r["hits"]) for (weight, _), r in zip(queries, results))

    def accept(self, request: dict, venue: dict) -> float:
        row = self.venues[venue["venue"]]
        return self._blend(accept_queries(with_weather(request), row, self.form))

    def extra(self, request: dict, venue: dict, extra: str) -> float:
        row = self.venues[venue["venue"]]
        return self._blend(extra_queries(with_weather(request), row)[extra])


class MeanPredictor:
    """The mean of two predictors' answers: the venue by id and by its properties together."""

    def __init__(self, first, second):
        self.first, self.second = first, second

    def accept(self, request: dict, venue: dict) -> float:
        return (self.first.accept(request, venue) + self.second.accept(request, venue)) / 2

    def extra(self, request: dict, venue: dict, extra: str) -> float:
        return self.first.extra(request, venue, extra)


class AutoPredictor:
    """The page's choice: by id when the venue has at least `min_support` proposals of its own, else by its properties."""

    def __init__(self, by_id, by_properties, proposals_per_venue: dict, min_support: int):
        self.by_id, self.by_properties, self.counts, self.min_support = by_id, by_properties, proposals_per_venue, min_support

    def accept(self, request: dict, venue: dict) -> float:
        chosen = self.by_id if self.counts.get(venue["venue"], 0) >= self.min_support else self.by_properties
        return chosen.accept(request, venue)

    def extra(self, request: dict, venue: dict, extra: str) -> float:
        return self.by_id.extra(request, venue, extra)

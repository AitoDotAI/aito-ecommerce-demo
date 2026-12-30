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

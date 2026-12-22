"""An Aito answer with no `hits` list is malformed, not "nothing found" (silent-fallback audit, 22.12.2026; docs/verification/silent-fallback-audit.md).

Each reader below used `res.get("hits", [])`, so a malformed answer read as an empty catalogue, no sales, no recommendation or no prediction, and
the view showed that as data. A well-formed empty answer (`{"total": 0, "hits": []}`) is still nothing found and passes.
"""

from __future__ import annotations

import pytest

from src import cache
from src.aito_client import AitoError
from src.catalogue_reads import read_all
from src.demand_service import _fetch_products, _fetch_sales, _seasonality
from src.filling_service import _predict_field as filling_predict_field
from src.hits_of import hits_of
from src.recommend_service import get_for_you
from src.review_triage_service import _predict_field as triage_predict_field

MALFORMED = {"offset": 0, "total": 3}          # a 200 with no hits list


class Engine:
    """Answers every read with `answer`."""

    def __init__(self, answer):
        self.answer = answer

    def search(self, *args, **kwargs):
        return self.answer

    def predict(self, *args, **kwargs):
        return self.answer

    def relate(self, *args, **kwargs):
        return self.answer

    def recommend(self, *args, **kwargs):
        return self.answer


def test_hits_of_passes_a_well_formed_empty_answer_and_refuses_one_without_a_list():
    assert hits_of({"total": 0, "hits": []}, "x") == []
    assert hits_of({"hits": [{"a": 1}]}, "x") == [{"a": 1}]
    for bad in (MALFORMED, None, {"hits": None}, {"hits": "nope"}):
        with pytest.raises(AitoError, match="no hits list"):
            hits_of(bad, "the products page")


def test_a_catalogue_read_of_a_malformed_answer_is_an_error_not_an_empty_catalogue():
    with pytest.raises(AitoError, match="no hits list"):
        read_all(Engine(MALFORMED), "products")
    assert read_all(Engine({"total": 0, "hits": []}), "products") == []


def test_the_demand_view_does_not_read_a_malformed_answer_as_no_sales_or_no_products():
    with pytest.raises(AitoError, match="no hits list"):
        _fetch_sales(Engine(MALFORMED))
    with pytest.raises(AitoError, match="no hits list"):
        _fetch_products(Engine(MALFORMED))


def test_the_seasonal_lifts_do_not_read_a_malformed_answer_as_no_lift():
    with pytest.raises(AitoError, match="no hits list"):
        _seasonality(Engine(MALFORMED))


def test_for_you_does_not_read_a_malformed_answer_as_nothing_to_recommend(monkeypatch):
    monkeypatch.setattr(cache, "get", lambda key: None)
    monkeypatch.setattr(cache, "set", lambda *args, **kwargs: None)
    with pytest.raises(AitoError, match="no hits list"):
        get_for_you(Engine(MALFORMED))


def test_filling_and_triage_do_not_read_a_malformed_answer_as_no_prediction():
    with pytest.raises(AitoError, match="no hits list"):
        filling_predict_field(Engine(MALFORMED), {"name": "x"}, "category", "Category", False)
    with pytest.raises(AitoError, match="no hits list"):
        triage_predict_field(Engine(MALFORMED), {"text": "x"}, "topic", "Topic")

"""A condition of `$why` in words (src/why_sentence.py). Pure functions, no Aito needed."""

from __future__ import annotations

import pytest

from src.why_sentence import describe


def has(word: str) -> dict:
    return {"text": {"$match": word}}


def lacks(word: str) -> dict:
    return {"$not": has(word)}


@pytest.mark.parametrize("proposition, sentence", [
    ({"$on": [{"$and": [lacks("reset"), lacks("link")]}, has("password")]},
     "text contains neither reset nor link, although it contains password"),
    ({"$on": [{"$and": [lacks("w4"), lacks("w1"), lacks("w2")]}, {"$or": [has("w0"), has("w3")]}]},
     "text contains none of w4, w1 or w2, although it contains w0 or w3"),
    ({"$on": [{"$not": {"$or": [has("a"), has("b")]}}, {"rating": 1}]},
     "text contains neither a nor b, although rating is 1"),
    ({"$on": [has("a"), has("b")]}, "text contains a, given that it contains b"),   # a presence is no "although"
    ({"$on": [lacks("a"), {"$and": [has("b"), {"rating": 2}]}]},
     "text does not contain a, although text contains b and rating is 2"),
    ({"$and": [{"$or": [has("a"), {"rating": 1}]}, {"on_sale": True}]},
     "(text contains a or rating is 1) and on_sale is true"),
    ({"$or": [lacks("a"), lacks("b")]}, "text does not contain a or text does not contain b"),
    ({"$not": {"$and": [has("a"), has("b")]}}, "not (text contains a and b)"),
    ({"pets": {"$and": [{"$match": "cat"}, {"$match": "dog"}]}}, "pets contains cat and dog"),
    ({"month": {"$not": "2026-04"}}, "month is not 2026-04"),
    ({"$not": {"amount": {"$gte": 10, "$lt": 50}}}, "not (amount >= 10 and amount < 50)"),
    ({"$not": {"text": {"$match": "a"}, "vendor": "X"}}, "not (text contains a and vendor is X)"),
    ({"$and": [{"amount": {"$gte": 10}}, {"amount": {"$gte": 20}}]}, "amount >= 10 and amount >= 20"),
    ({"$on": [{"$not": {"amount": {"$gt": 9}}}, {"amount": {"$gt": 5}}]}, "not (amount > 9), although amount > 5"),
    ({"name": {"$startsWith": "Pet"}}, "name starts with Pet"),
    ({"price": {"$numeric": 5}}, "price is 5"),
    # "it" stands for the field only when both sides are about that one field, whatever the words are
    ({"$on": [{"$not": {"context.text": {"$match": "text"}}}, has("text")]},
     "context.text does not contain text, although text contains text"),
    ({"$on": [{"$not": {"$and": [has("a"), has("b")]}}, has("c")]}, "not (text contains a and b), given that text contains c"),
    ({"$on": [lacks("a"), {"$not": {"$and": [has("b"), has("c")]}}]}, "text does not contain a, although not (text contains b and c)"),
    ({"$on": [lacks("a"), {"$or": [has("b"), {"rating": 1}]}]}, "text does not contain a, although text contains b or rating is 1"),
])
def test_a_condition_reads_as_a_sentence(proposition, sentence):
    assert describe(proposition) == sentence


@pytest.mark.parametrize("proposition, text", [
    ({"$near": [1, 2]}, '{"$near": [1, 2]}'),
    ({"age": {"$near": 6}}, '{"age": {"$near": 6}}'),
    ({"$on": [{"$near": 1}, has("b")]}, '{"$near": 1}, given that text contains b'),
    ({"$and": [{"$near": 1}, has("b")]}, '{"$near": 1} and text contains b'),
])
def test_an_unknown_operator_is_shown_as_it_came(proposition, text):
    assert describe(proposition) == text


@pytest.mark.parametrize("odd", [None, {}, [], "x", 3, {"$on": []}, {"$on": [has("a")]}, {"$on": "x"}, {"$on": [None, {}]},
                                 {"$and": []}, {"$and": None}, {"$or": {}}, {"$not": None}, {"$not": {}}, {"f": None}, {"f": {}}])
def test_no_shape_is_an_error_or_an_empty_text(odd):
    assert describe(odd).strip()


def test_the_backtest_report_prints_the_sentence_as_it_is():
    from src.backtest_aito import why_line
    from src.why_processor import process_why

    why = process_why({"type": "product", "factors": [
        {"type": "baseP", "value": 0.5},
        {"type": "relatedPropositionLift", "value": 0.4, "proposition": {"$on": [lacks("a"), has("b")]}}]}, "x", actual_p=0.2)

    assert why_line(why) == "base 50.0%; ×0.40 when text does not contain a, although it contains b; p 20.0%"

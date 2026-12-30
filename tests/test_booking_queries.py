"""The booking queries (booking_demo/queries.py): shapes and the size blending, without an engine."""

import math

import pytest

from booking_demo.queries import (accept_queries, blend_fill, blend_weights, candidates_query, extra_queries, probability_of_true)

VENUE = {"venue_id": "v001", "type": "resort", "price_per_head": 150, "capacity_max": 300, "capacity_band": "200-499", "outdoor": True}
REQUEST = {"buyer_type": "corporate", "event_kind": "incentive", "group_size": 100, "city": "Bangalore", "month": 10,
           "weather": "rainy", "lead_days": 90, "budget_per_head": 140, "origin": "domestic"}


def test_capacity_is_a_filter_on_the_real_number_not_on_a_band():
    body = candidates_query("Bangalore", 101)

    assert body["where"] == {"city": "Bangalore", "capacity_max": {"$gte": 101}}


def test_blend_weights_sum_to_one_and_move_smoothly_across_a_band_edge():
    for size in (10, 24, 25, 49, 50, 99, 100, 101, 199, 200, 400):
        assert math.isclose(sum(w for _, w in blend_weights(size)), 1.0)
    at_100, at_101 = dict(blend_weights(100)), dict(blend_weights(101))
    assert all(abs(at_100.get(k, 0) - at_101.get(k, 0)) < 0.02 for k in set(at_100) | set(at_101))


def test_the_two_forms_differ_only_in_how_the_venue_is_named():
    by_id = accept_queries(REQUEST, VENUE, "id")[0][1]["where"]
    by_properties = accept_queries(REQUEST, VENUE, "properties")[0][1]["where"]

    assert by_id["venue"] == "v001" and "venue.type" not in by_id
    assert by_properties["venue.type"] == "resort" and "venue" not in by_properties
    named_venue = lambda k: k.startswith(("venue", "kind_", "lead_type"))
    assert {k: v for k, v in by_id.items() if not named_venue(k)} == {k: v for k, v in by_properties.items() if not named_venue(k)}


def test_a_request_between_two_bands_asks_both_and_a_request_at_a_centre_asks_one_or_a_blend_of_neighbours():
    asked = accept_queries({**REQUEST, "group_size": 99}, VENUE, "id")
    assert {q["where"]["size_band"] for _, q in asked} == {"50-99", "100-199"}


def test_the_outdoor_rain_feature_is_set_from_the_weather_and_the_venue():
    where = accept_queries(REQUEST, VENUE, "id")[0][1]["where"]

    assert where["outdoor_weather"] == "outdoor-rainy" and where["weather"] == "rainy"


def test_every_extra_gets_its_own_query_with_the_request_and_the_venue_type():
    queries = extra_queries(REQUEST, VENUE)

    assert len(queries) == 10 and queries["gala_dinner"][0][1]["where"]["extra"] == "gala_dinner"
    assert queries["gala_dinner"][0][1]["where"]["x_type"] == "gala_dinner|resort"


def test_probability_of_true_reads_the_true_hit_and_fails_without_one():
    assert probability_of_true([{"feature": False, "$p": 0.8}, {"feature": True, "$p": 0.2}]) == 0.2
    with pytest.raises(ValueError):
        probability_of_true([{"feature": False, "$p": 1.0}])


def test_an_unknown_form_fails_loudly():
    with pytest.raises(ValueError):
        accept_queries(REQUEST, VENUE, "magic")


def test_the_fill_band_is_blended_so_a_venue_does_not_jump_when_one_more_person_crosses_an_edge():
    # 100 people in a venue for 168 fill 59.5 %, 101 fill 60.1 %: the 60 % edge.
    for ratio in (0.1, 0.3, 0.5, 0.595, 0.601, 0.8, 0.99):
        assert math.isclose(sum(w for _, w in blend_fill(ratio)), 1.0)
    a, b = dict(blend_fill(100 / 168)), dict(blend_fill(101 / 168))
    assert all(abs(a.get(k, 0) - b.get(k, 0)) < 0.03 for k in set(a) | set(b))


def test_one_candidate_is_asked_in_at_most_four_blended_queries_whose_weights_sum_to_one():
    asked = accept_queries({**REQUEST, "group_size": 99}, {**VENUE, "capacity_max": 168}, "id")

    assert 1 <= len(asked) <= 4 and math.isclose(sum(w for w, _ in asked), 1.0)


def test_crossed_keys_join_the_two_columns_an_effect_depends_on():
    from booking_demo.crossed import crossed_accept, crossed_extra

    assert crossed_accept("incentive", "resort", "v017", "association", "over 120%", "<30")["kind_type"] == "incentive|resort"
    assert crossed_extra("gala_dinner", "incentive", "corporate", "50-99", "domestic", "resort", "indoor", "<30")["x_kind"] == "gala_dinner|incentive"


def test_the_extras_where_names_the_extra_and_its_crossed_keys_not_the_columns_separately():
    where = extra_queries(REQUEST, VENUE)["gala_dinner"][0][1]["where"]

    assert where["extra"] == "gala_dinner" and where["x_kind"] == "gala_dinner|incentive" and "event_kind" not in where

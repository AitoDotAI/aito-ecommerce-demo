"""The booking world's closed-form truth (booking_demo/truth.py): the planted patterns, one test each."""

import pytest

from booking_demo.truth import Request, Venue, accept_probability, extra_probability, rainy


def venue(**over) -> Venue:
    base = dict(venue_id="v1", city="Bangalore", type="city_hotel", capacity_max=300, price_per_head=100, outdoor=False)
    return Venue(**{**base, **over})


def request(**over) -> Request:
    base = dict(buyer_type="corporate", event_kind="conference", group_size=100, city="Bangalore", month=1,
                lead_days=90, budget_per_head=120, origin="domestic")
    return Request(**{**base, **over})


def test_a_venue_below_the_group_size_is_all_but_never_accepted():
    assert accept_probability(request(group_size=301), venue()) < 0.03


def test_the_truth_does_not_jump_between_100_and_101_people():
    step = abs(accept_probability(request(group_size=101), venue()) - accept_probability(request(group_size=100), venue()))
    assert step < 0.01


def test_a_venue_over_budget_is_accepted_less():
    cheap = accept_probability(request(), venue(price_per_head=100))
    dear = accept_probability(request(), venue(price_per_head=200))
    assert dear < cheap - 0.1


def test_associations_mind_price_more_than_companies():
    corp = accept_probability(request(), venue(price_per_head=160)) - accept_probability(request(), venue(price_per_head=100))
    assoc = (accept_probability(request(buyer_type="association"), venue(price_per_head=160))
             - accept_probability(request(buyer_type="association"), venue(price_per_head=100)))
    assert assoc < corp < 0


def test_a_resort_suits_an_incentive_better_than_a_conference_centre():
    incentive = request(event_kind="incentive")
    assert (accept_probability(incentive, venue(type="resort")) >
            accept_probability(incentive, venue(type="conference_centre")) + 0.1)


def test_outdoor_venues_lose_in_the_rainy_season_in_any_city():
    # One rule for every city: Bangalore in October is rainy, Dubai in October is not.
    for city, month, wet in [("Bangalore", 10, True), ("Dubai", 10, False), ("Mumbai", 7, True), ("Bangalore", 1, False)]:
        assert rainy(city, month) is wet
    outdoor = venue(outdoor=True, type="resort")
    wet_p = accept_probability(request(month=10), outdoor)
    dry_p = accept_probability(request(month=1), outdoor)
    assert wet_p < dry_p - 0.1
    indoor = venue(outdoor=False)
    assert abs(accept_probability(request(month=10), indoor) - accept_probability(request(month=1), indoor)) < 1e-9


def test_a_venue_rating_changes_nothing():
    # Rating is not a field of the truth at all: the null that the demo must not find.
    assert "rating" not in Venue.__dataclass_fields__


def test_probabilities_stay_between_zero_and_one():
    for size in (5, 100, 400):
        for price in (40, 400):
            assert 0 < accept_probability(request(group_size=size), venue(price_per_head=price, capacity_max=500)) < 1


def test_av_equipment_is_added_at_big_conferences_not_at_small_ones():
    big = extra_probability("av_equipment", request(group_size=200), venue())
    small = extra_probability("av_equipment", request(group_size=20), venue())
    assert big > small + 0.2


def test_airport_transfer_follows_international_buyers():
    intl = extra_probability("airport_transfer", request(origin="international"), venue())
    home = extra_probability("airport_transfer", request(origin="domestic"), venue())
    assert intl > home + 0.2


def test_the_decoy_extra_has_one_rate_for_every_request():
    rates = {round(extra_probability("welcome_flowers", request(event_kind=k, group_size=s), venue(type=t)), 9)
             for k in ("conference", "incentive") for s in (20, 300) for t in ("resort", "city_hotel")}
    assert len(rates) == 1


def test_a_team_activity_suffers_outdoors_in_the_rain():
    outdoor = venue(outdoor=True)
    wet = extra_probability("team_activity", request(event_kind="offsite", month=10), outdoor)
    dry = extra_probability("team_activity", request(event_kind="offsite", month=1), outdoor)
    assert wet < dry - 0.15


def test_an_unknown_extra_fails_loudly():
    with pytest.raises(KeyError):
        extra_probability("minibar", request(), venue())

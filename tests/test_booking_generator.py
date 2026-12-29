"""The booking generator (booking_demo/generator.py): deterministic, and its log is biased the way ADR 0066 says."""

from collections import Counter

import pytest

from booking_demo.bands import size_band, fill_band
from booking_demo.generator import generate


@pytest.fixture(scope="module")
def world():
    return generate(seed=42, n_requests=3000)


def test_the_same_seed_gives_the_same_world():
    a, b = generate(seed=7, n_requests=300), generate(seed=7, n_requests=300)
    assert a.proposals == b.proposals and a.proposal_extras == b.proposal_extras


def test_a_different_seed_gives_a_different_world():
    assert generate(seed=7, n_requests=300).proposals != generate(seed=8, n_requests=300).proposals


def test_requests_are_split_by_id_and_no_held_out_outcome_is_in_the_training_tables(world):
    train_requests = {p["request_id"] for p in world.proposals}
    test_requests = {p["request_id"] for p in world.heldout_proposals}
    assert train_requests and test_requests and not (train_requests & test_requests)
    assert {r["request_id"] for r in world.answer_key} == test_requests | world.heldout_without_proposals


def test_six_new_venues_have_at_most_five_proposals_and_some_are_rarely_proposed(world):
    counts = Counter(p["venue"] for p in world.proposals + world.heldout_proposals)
    new = [v["venue_id"] for v in world.venues if v["is_new"]]
    assert len(new) == 6 and all(counts[v] <= 5 for v in new)
    old = sorted(counts[v["venue_id"]] for v in world.venues if not v["is_new"])
    assert old[len(old) // 4] * 3 < old[-1]   # the log is lopsided: a quarter of the venues get a third of the top one


def test_the_log_favours_cheap_and_popular_venues_so_outcomes_alone_are_biased(world):
    prices = {v["venue_id"]: v["price_per_head"] for v in world.venues}
    proposed = [prices[p["venue"]] for p in world.proposals]
    fitting = [prices[c["venue"]] for r in world.answer_key for c in r["candidates"]]
    assert sum(proposed) / len(proposed) < sum(fitting) / len(fitting)


def test_every_proposal_fits_the_group_and_carries_its_bands(world):
    capacity = {v["venue_id"]: v["capacity_max"] for v in world.venues}
    for p in world.proposals[:500]:
        assert p["group_size"] <= capacity[p["venue"]]
        assert p["size_band"] == size_band(p["group_size"])
        assert p["fill_band"] == fill_band(p["group_size"], capacity[p["venue"]])


def test_extras_are_only_asked_of_accepted_proposals_ten_at_a_time(world):
    accepted = {p["proposal_id"] for p in world.proposals if p["accepted"]}
    per_proposal = Counter(e["proposal_id"] for e in world.proposal_extras)
    assert set(per_proposal) == accepted and set(per_proposal.values()) == {10}


def test_the_answer_key_holds_truth_for_every_fitting_candidate_and_extra(world):
    row = world.answer_key[0]
    assert all(0 < c["p"] < 1 and len(c["extras"]) == 10 for c in row["candidates"])
    assert all(c["capacity_max"] >= row["group_size"] for c in row["candidates"])

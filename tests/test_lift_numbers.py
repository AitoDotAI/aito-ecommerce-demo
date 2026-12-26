"""Lifts as numbers to send and to order by (src/lift_numbers.py)."""

import math

import pytest

from src.lift_numbers import impact, lift_text, round_lift
from src.why_processor import process_why


@pytest.mark.parametrize("lift, sent, text", [
    (0.0052, 0.0052, "0.0052"), (0.00043219, 0.000432, "0.00043"), (0.0, 0.0, "0.00"),
    (0.05, 0.05, "0.05"), (0.31249, 0.312, "0.31"), (1.3, 1.3, "1.30"), (7.96849, 7.968, "7.97"),   # as before
])
def test_a_small_lift_keeps_its_digits_and_the_others_are_as_before(lift, sent, text):
    assert (round_lift(lift), lift_text(lift)) == (sent, text)


def test_a_lift_of_zero_has_the_largest_impact_and_no_error():
    assert impact(0.0) == math.inf > impact(0.0004) > impact(0.5) == pytest.approx(impact(2.0))


def _lift(value, *words):
    members = [{"text": {"$match": w}} for w in words]
    return {"type": "relatedPropositionLift", "value": value, "proposition": members[0] if len(members) == 1 else {"$and": members}}


@pytest.mark.parametrize("small", [0.0004, 0.0])
def test_the_popover_gets_a_small_lift_alone_and_inside_a_group(small):
    why = {"type": "product", "factors": [{"type": "baseP", "value": 0.34}, _lift(2.0, "c"), _lift(small, "a", "b"), _lift(0.9, "a")]}

    first, second = process_why(why, "x", actual_p=0.0002)["lifts"]

    assert (first["joint_lift"], first["lift"]) == (small, pytest.approx(small * 0.9))
    assert second["lift"] == 2.0

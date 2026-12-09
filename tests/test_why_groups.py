"""`arrange_lifts` (src/why_groups.py): the popover's rows from a `$why`'s flat lifts."""

import math

from src.why_groups import arrange_lifts


def lift(value: float, *propositions: dict) -> dict:
    return {"lift": value, "propositions": list(propositions)}


def condition(field: str, value: str) -> dict:
    return {"field": field, "value": value}


def test_a_lift_without_propositions_stays_a_row_so_the_rows_still_multiply_to_the_total():
    # A defensive guard: the 500s came from the parser missing `$or` (tests/test_why_processor.py), which left no conditions.
    plain = lift(1.8, condition("rating", "5"))
    bare = lift(0.6)

    rows = arrange_lifts([plain, bare])

    assert bare in rows
    assert math.isclose(math.prod(r["lift"] for r in rows), 1.8 * 0.6)


def test_a_lift_without_propositions_beside_a_group_does_not_break_the_grouping():
    group = lift(2.0, condition("word", "a"), condition("word", "b"))
    member = lift(0.5, condition("word", "a"))
    bare = lift(0.9)

    rows = arrange_lifts([group, member, bare])

    assert math.isclose(math.prod(r["lift"] for r in rows), 2.0 * 0.5 * 0.9)
    assert any(r.get("members") for r in rows) and bare in rows

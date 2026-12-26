"""`$why` tree parsing — the explanation popover's data (WhyPopover).

`_predict ... select [$why]` returns the same explanation tree in two
encodings: v1 (Rep1) wraps proposition values in an operator (`$has`)
and groups conjunctions under `$and`; v2 (Rep2) uses `$match` for text
matches, returns bare values for other fields, and groups under
`$group`. The popover must read either — a parser that understood only
v1 silently dropped every factor's conditions on v2, which is the
demo-effect defect the accounting demo hit (its `$why` degraded to a
bare base rate with no error). These tests pin BOTH encodings so a
future change to one path can't quietly break the other.

Pure functions — no live Aito needed, so they run in `./do test`.
"""

from __future__ import annotations

import pytest

from src.why_processor import _flatten_proposition, process_why

RESET_LINK_GIVEN_PASSWORD = {"$on": [
    {"$and": [{"$not": {"text": {"$match": "reset"}}}, {"$not": {"text": {"$match": "link"}}}]},
    {"text": {"$match": "password"}}]}


# ── Proposition flattening: the two API encodings ────────────────────


def test_v1_conjunction_and_has_flattens_to_field_value_pairs():
    """v1: `{$and: [{name: {$has: v}}, ...]}` → one {field, value} each."""
    prop = {"$and": [
        {"name": {"$has": "hill's"}},
        {"name": {"$has": "food"}},
    ]}
    assert _flatten_proposition(prop) == [
        {"field": "name", "value": "hill's"},
        {"field": "name", "value": "food"},
    ]


def test_v2_group_and_match_flattens_to_the_same_pairs():
    """v2: `{$group: [{name: {$match: v}}, ...]}` must flatten to real
    values — not an empty list (which drops the card's conditions) and
    not a stringified `{'$match': ...}` dict (which prints raw JSON in
    the popover). This is the accounting-class regression guard."""
    prop = {"$group": [
        {"name": {"$match": "turkey"}},
        {"name": {"$match": "dog"}},
    ]}
    assert _flatten_proposition(prop) == [
        {"field": "name", "value": "turkey"},
        {"field": "name", "value": "dog"},
    ]


def test_v2_bare_value_flattens():
    """v2 non-text fields return the bare value with no operator wrapper."""
    assert _flatten_proposition({"vendor": "Kesko"}) == [
        {"field": "vendor", "value": "Kesko"},
    ]


def test_single_field_match_flattens():
    """A lone (non-conjunction) v2 `$match` proposition still yields its
    value, not the wrapper dict."""
    assert _flatten_proposition({"name": {"$match": "2kg"}}) == [
        {"field": "name", "value": "2kg"},
    ]


def test_not_propagates_negate_flag():
    """`$not` marks its inner propositions as negated (rendered 'is not')."""
    out = _flatten_proposition({"$not": {"pet_type": {"$has": "cat"}}})
    assert out == [{"field": "pet_type", "value": "cat", "negate": True}]


# ── Full-tree walk: a compound v2 lift keeps its conditions ──────────


def _tree(proposition: dict) -> dict:
    """A minimal `_predict $why` tree with one baseP + one lift."""
    return {"type": "product", "factors": [
        {"type": "baseP", "value": 0.3458},
        {"type": "relatedPropositionLift", "value": 1.48,
         "proposition": proposition},
    ]}


def test_process_why_v2_group_keeps_lift_conditions():
    """The whole reason the parser exists: on v2 a compound lift must
    still carry its 'when field is value' conditions. An empty
    `propositions` here is exactly the silent degradation we guard
    against — the card would show a bare `× 1.48` with no explanation."""
    v2_tree = _tree({"$group": [
        {"name": {"$match": "turkey"}},
        {"name": {"$match": "dog"}},
    ]})
    out = process_why(v2_tree, predicted_value="dry-food", actual_p=0.98)
    assert out is not None
    assert out["base_p"] == 0.3458
    assert len(out["lifts"]) == 1
    props = out["lifts"][0]["propositions"]
    assert props == [
        {"field": "name", "value": "turkey"},
        {"field": "name", "value": "dog"},
    ]


def test_process_why_v1_and_v2_produce_identical_conditions():
    """Same explanation, two encodings, one rendered result — the
    property the compat fix guarantees."""
    v1 = _tree({"$and": [{"name": {"$has": "turkey"}}, {"name": {"$has": "dog"}}]})
    v2 = _tree({"$group": [{"name": {"$match": "turkey"}}, {"name": {"$match": "dog"}}]})
    a = process_why(v1, predicted_value="dry-food", actual_p=0.98)
    b = process_why(v2, predicted_value="dry-food", actual_p=0.98)
    assert a == b


def test_process_why_returns_none_without_base():
    """No baseP in the tree → no explanation (the popover shows nothing
    rather than a misleading partial chain)."""
    tree = {"type": "product", "factors": [
        {"type": "relatedPropositionLift", "value": 1.48,
         "proposition": {"name": {"$has": "turkey"}}},
    ]}
    assert process_why(tree, predicted_value="x", actual_p=0.5) is None


# ── Groups and order: what the popover lists ─────────────────────────
#
# Aito lists a joint lift for several conditions that hold together AND,
# separately, a small lift for each of those conditions on its own (the
# residual after the joint). Shown as separate lines they look like copies of one
# row (the Product filling popover had ten). So a group is ONE row whose lift is
# joint × its members' lifts, which keeps the chain multiplying out, with the parts
# listed inside it; rows are ordered by how far their lift is from 1.


def _lift(value, *propositions):
    proposition = propositions[0] if len(propositions) == 1 else {"$group": list(propositions)}
    return {"type": "relatedPropositionLift", "value": value, "proposition": proposition}


def _why(*lifts):
    return {"type": "product", "factors": [
        {"type": "baseP", "value": 0.38, "proposition": {"pet_type": "dog"}}, *lifts]}


def test_a_group_and_its_residuals_are_one_row_with_the_parts_inside():
    tree = _why(
        _lift(1.011, {"name": {"$match": "Plan"}}),
        _lift(1.329, {"brand": "Hill's"}, {"name": {"$match": "Plan"}}, {"name": {"$match": "Science"}}),
        _lift(1.011, {"name": {"$match": "Science"}}),
        _lift(1.011, {"brand": "Hill's"}),
        _lift(2.606, {"name": {"$match": "Dog"}}),
    )
    out = process_why(tree, predicted_value="dog", actual_p=0.98)
    rows = out["lifts"]
    assert [len(r["propositions"]) for r in rows] == [1, 3]      # the group, then "Dog" is first
    group = next(r for r in rows if len(r["propositions"]) == 3)
    assert group["joint_lift"] == 1.329
    assert group["lift"] == round(1.329 * 1.011 ** 3, 3)           # joint × the three residuals
    # Equal strength, so Aito's order is kept.
    assert [m["propositions"][0]["value"] for m in group["members"]] == ["Plan", "Science", "Hill's"]
    assert all(m["lift"] == 1.011 for m in group["members"])
    assert len(rows) == 2                                            # no residual left as its own row


def test_the_chain_still_multiplies_out_after_grouping():
    """Grouping must not change the product of the lifts, which the popover prints as an equation."""
    singles = [1.011, 1.011, 2.606]   # the two members of the group, and "Dog"
    tree = _why(
        _lift(1.329, {"brand": "Hill's"}, {"name": {"$match": "Plan"}}),
        _lift(1.011, {"brand": "Hill's"}),
        _lift(1.011, {"name": {"$match": "Plan"}}),
        _lift(2.606, {"name": {"$match": "Dog"}}),
    )
    out = process_why(tree, predicted_value="dog", actual_p=0.98)
    before = 1.329
    for s in singles:
        before *= s
    after = 1.0
    for r in out["lifts"]:
        after *= r["lift"]
    assert abs(before - after) < 0.01


def test_rows_are_ordered_by_how_far_the_lift_is_from_one_either_way():
    """|log lift|: a protective 0.5 (log −0.69) outranks an 1.8 (log 0.59)."""
    tree = _why(
        _lift(1.1, {"name": {"$match": "Food"}}),
        _lift(1.8, {"name": {"$match": "Turkey"}}),
        _lift(0.5, {"name": {"$match": "Sensitive"}}),
        _lift(2.6, {"name": {"$match": "Dog"}}),
    )
    out = process_why(tree, predicted_value="dog", actual_p=0.98)
    assert [r["propositions"][0]["value"] for r in out["lifts"]] == ["Dog", "Sensitive", "Turkey", "Food"]


def test_a_single_condition_that_is_in_two_groups_goes_to_the_larger_one():
    tree = _why(
        _lift(1.2, {"a": "1"}, {"b": "2"}),
        _lift(1.5, {"a": "1"}, {"b": "2"}, {"c": "3"}),
        _lift(1.1, {"b": "2"}),
    )
    out = process_why(tree, predicted_value="x", actual_p=0.5)
    by_size = {len(r["propositions"]): r for r in out["lifts"]}
    assert [m["propositions"][0]["field"] for m in by_size[3]["members"]] == ["b"]
    assert "members" not in by_size[2]


def test_a_single_condition_outside_every_group_stays_its_own_row():
    tree = _why(
        _lift(1.4, {"a": "1"}, {"b": "2"}),
        _lift(1.3, {"z": "9"}),
    )
    out = process_why(tree, predicted_value="x", actual_p=0.5)
    assert sorted(len(r["propositions"]) for r in out["lifts"]) == [1, 2]
    assert all("members" not in r for r in out["lifts"])


def test_an_absence_is_a_member_only_of_a_group_that_also_holds_the_absence():
    """`negate` is part of the identity: 'has Plan' is not the residual of a group that says 'no Plan'."""
    tree = _why(
        _lift(1.4, {"a": "1"}, {"$not": {"name": {"$match": "Plan"}}}),
        _lift(1.1, {"name": {"$match": "Plan"}}),
    )
    out = process_why(tree, predicted_value="x", actual_p=0.5)
    assert len(out["lifts"]) == 2
    assert all("members" not in r for r in out["lifts"])


def test_a_single_word_absence_is_one_negated_condition():
    out = _flatten_proposition({"$not": {"text": {"$match": "still"}}})

    assert out == [{"field": "text", "value": "still", "negate": True}]


def test_a_multi_word_absence_is_one_negated_condition_per_word():
    # Engine v2.13.2 renders "neither word is in the text" as $not over $or. It returned [] before, and the
    # popover's grouping then indexed an empty list (HTTP 500 on /api/product-filling and /api/review-triage).
    out = _flatten_proposition({"$not": {"$or": [{"text": {"$match": "link"}}, {"text": {"$match": "i"}}]}})

    assert out == [{"field": "text", "value": "link", "negate": True},
                   {"field": "text", "value": "i", "negate": True}]


# ── "A, given B" and other conditions that are no field and value ────
#
# `$on` is the query language's "A, given B". As field-and-value pairs it had no form, so its
# lift was shown without a text. It is said as one sentence instead (src/why_sentence.py).


def test_an_absence_given_a_present_word_is_said_as_a_sentence():
    assert _flatten_proposition(RESET_LINK_GIVEN_PASSWORD) == [
        {"field": "", "value": "text contains neither reset nor link, although it contains password", "sentence": True}]


def test_a_sentence_replaces_the_highlight_because_marked_words_cannot_say_although():
    tree = _tree(RESET_LINK_GIVEN_PASSWORD)
    tree["factors"][1]["highlight"] = [{"score": 1.0, "field": "$context.text", "highlight": "my «password» expired"}]

    [lift] = process_why(tree, predicted_value="it", actual_p=0.01)["lifts"]

    assert lift["lift"] == 1.48 and lift["highlight"] is None
    assert lift["propositions"][0]["value"].endswith("although it contains password")


def test_an_unknown_operator_is_shown_as_text_and_its_lift_is_kept():
    out = process_why(_tree({"$near": [{"text": {"$match": "a"}}, 3]}), predicted_value="it", actual_p=0.5)

    assert out["lifts"][0]["lift"] == 1.48
    assert out["lifts"][0]["propositions"] == [
        {"field": "", "value": '{"$near": [{"text": {"$match": "a"}}, 3]}', "sentence": True}]


@pytest.mark.parametrize("operator", ["$has", "$is", "$match", "$numeric", "$startsWith"])
def test_the_ordinary_operators_keep_their_chip_and_their_highlight_alone_and_in_a_group(operator):
    single, group = {"text": {operator: 6}}, {"$group": [{"text": {operator: 6}}, {"rating": 1}]}
    chip = {"field": "text", "value": "6"}
    for proposition, chips in ((single, [chip]), (group, [chip, {"field": "rating", "value": "1"}])):
        tree = _tree(proposition)
        tree["factors"][1]["highlight"] = [{"score": 1.0, "field": "$context.text", "highlight": "a «6» here"}]

        [lift] = process_why(tree, predicted_value="it")["lifts"]

        assert lift["propositions"] == chips
        assert lift["highlight"] == {"field": "text", "marked_text": "a «6» here"}


@pytest.mark.parametrize("negated, sentence", [
    ({"amount": {"$gte": 10, "$lt": 50}}, "not (amount >= 10 and amount < 50)"),
    ({"text": {"$match": "a"}, "vendor": "X"}, "not (text contains a and vendor is X)"),
    ({"$and": [{"text": {"$match": "a"}}, {"text": {"$match": "b"}}]}, "not (text contains a and b)"),
    ({"$or": [{"text": {"$match": "a"}, "vendor": "X"}, {"rating": 1}]}, "not (text contains a and vendor is X) and rating is not 1"),
])
def test_not_over_several_conditions_is_never_one_negation_each(negated, sentence):
    assert _flatten_proposition({"$not": negated}) == [{"field": "", "value": sentence, "sentence": True}]


def test_a_not_inside_the_field_is_a_negated_condition_and_two_nots_cancel():
    # {"month": {"$not": v}} was shown as "month is v".
    assert _flatten_proposition({"month": {"$not": "2026-04"}}) == [{"field": "month", "value": "2026-04", "negate": True}]
    assert _flatten_proposition({"$not": {"$not": {"rating": 1}}}) == [{"field": "rating", "value": "1"}]


def test_a_sentence_inside_a_group_stands_beside_the_groups_other_conditions():
    out = _flatten_proposition({"$group": [{"rating": 1}, RESET_LINK_GIVEN_PASSWORD]})

    assert out[0] == {"field": "rating", "value": "1"}
    assert out[1]["sentence"] and out[1]["value"].startswith("text contains neither reset nor link")


def test_the_chain_still_multiplies_out_with_a_sentence_in_it():
    tree = {"type": "product", "factors": [
        {"type": "baseP", "value": 0.5},
        {"type": "relatedPropositionLift", "value": 0.0052, "proposition": RESET_LINK_GIVEN_PASSWORD},
        {"type": "relatedPropositionLift", "value": 2.0, "proposition": {"text": {"$match": "password"}}}]}

    assert [r["lift"] for r in process_why(tree, predicted_value="it")["lifts"]] == [0.0052, 2.0]


@pytest.mark.parametrize("proposition, sentence", [
    ({"tenure_months": {"$gt": 6}}, "tenure_months > 6"),
    ({"tenure_months": {"$gte": 6}}, "tenure_months >= 6"),
    ({"tenure_months": {"$lt": 6.5}}, "tenure_months < 6.5"),
    ({"tenure_months": {"$lte": 6}}, "tenure_months <= 6"),
    ({"tenure_months": {"$gte": 6, "$lt": 18}}, "tenure_months >= 6 and tenure_months < 18"),
    ({"tenure_months": {"$lte": 18, "$gt": 6}}, "tenure_months <= 18 and tenure_months > 6"),
    ({"$not": {"tenure_months": {"$gte": 6}}}, "not (tenure_months >= 6)"),
    ({"tenure_months": {"$not": {"$gte": 6}}}, "not (tenure_months >= 6)"),
    ({"$on": [{"tenure_months": {"$gte": 6}}, {"vendor": "X"}]}, "tenure_months >= 6, given that vendor is X"),
    ({"$on": [{"vendor": "X"}, {"tenure_months": {"$gte": 6, "$lt": 18}}]},
     "vendor is X, given that tenure_months >= 6 and tenure_months < 18"),
])
def test_a_comparison_says_its_direction_and_never_reads_is(proposition, sentence):
    # The popover prints a field and a value as "tenure_months is 6", which is another condition.
    assert _flatten_proposition(proposition) == [{"field": "", "value": sentence, "sentence": True}]


def test_a_comparison_in_a_group_stands_beside_the_ordinary_conditions_and_drops_the_highlight():
    tree = _tree({"$group": [{"rating": 1}, {"month": {"$gte": 6}}, {"month": {"$lt": 9}}]})
    tree["factors"][1]["highlight"] = [{"score": 1.0, "field": "$context.month", "highlight": "«6»"}]

    [lift] = process_why(tree, predicted_value="it")["lifts"]

    assert lift["highlight"] is None
    assert lift["propositions"] == [{"field": "rating", "value": "1"},
                                    {"field": "", "value": "month >= 6", "sentence": True},
                                    {"field": "", "value": "month < 9", "sentence": True}]


@pytest.mark.parametrize("proposition", [
    {"month": {"$near": 6}},
    {"month": {"$gte": 6, "$near": 7}},
    {"month": {"$gte": {"$near": 6}}},
    {"text": {"$match": {"$near": "a"}}},
    {"month": [6, 7]},
    {"$near": [{"month": 6}, 3]},
    {"$on": [{"month": {"$near": 6}}, {"month": {"$gte": 6}}]},
])
def test_what_has_no_words_is_shown_as_it_came_and_never_reads_is(proposition):
    items = _flatten_proposition(proposition)

    assert items and all(item.get("sentence") for item in items)
    assert " is " not in " ".join(item["value"] for item in items)
    if "$near" in str(proposition):
        assert "$near" in str(items)

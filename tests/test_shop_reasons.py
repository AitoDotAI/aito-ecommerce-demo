"""Reading a product's reasons from `_recommend`'s `$why` (src/shop_reasons.py).

The `$why` below is the shape Aito 2.11.4 returned for a guinea-pig owner
with a cage in the cart, on a fruit treat (2026-10-17), trimmed to the
factors used, with the `where` fields renamed to ADR 0033's context form.
"""

import pytest

from src.aito_client import AitoError
from src.shop_ranking import ShopItem
from src.shop_grid import without_shared_own_history
from src.shop_reasons import PETS, YOURS, Reason, reasons_for

SKU = "SKU-PT-0553"


def why(*nested, sku=SKU):
    return {"type": "product", "factors": [
        {"type": "baseP", "proposition": {"purchased": True}, "value": 0.105},
        {"type": "hitLinkPropositionLift", "proposition": {"product_sku": {"$has": sku}}, "value": 1.05},
        {"type": "hitPropositionLift", "proposition": {"product_sku": {"$has": sku}}, "value": 7.97,
         "factors": [{"type": "relatedPropositionLift", "proposition": p, "value": v} for p, v in nested]},
        # Lifts of *other* products not being the hit: not this product's reasons.
        {"type": "hitPropositionLift", "proposition": {"$not": {"product_sku": {"$has": "SKU-PT-0545"}}},
         "value": 0.98, "factors": [{"type": "relatedPropositionLift",
                                     "proposition": {"context.month": "2026-04"}, "value": 9.0}]},
    ]}


def test_the_largest_lifts_nested_under_the_product_itself_are_its_reasons():
    reasons = reasons_for(why(({"context.customer.pets": {"$and": [{"$match": "small_animal"}]}}, 1.49),
                              ({"context.month": "2026-04"}, 1.32),
                              ({"$and": [{"context.basket_categories": {"$match": "small_animal_hay"}}]}, 1.04)),
                          SKU)

    # ×1.04 is below MIN_REASON_LIFT; the other product's ×9.0 isn't this one's.
    assert reasons == [Reason("Fits your pets", 1.49), Reason("Sells in April", 1.32)]


def test_the_carts_factors_multiply_into_one_reason():
    reasons = reasons_for(why(({"$and": [{"context.basket_categories": {"$match": "small_animal_cage"}}]}, 1.25),
                              ({"$and": [{"context.basket_categories": {"$match": "small_animal_accessories"}}]}, 2.38)),
                          SKU)

    assert reasons == [Reason("Goes with your cart", 2.97)]   # 1.25 × 2.38


def test_a_joint_group_is_never_shown_as_a_reason():
    # A `$group` is Aito's joint estimate of several conditions; it can rest on
    # no rows at all, so until `$why` reports support it isn't a reason.
    group = {"$group": [{"$and": [{"context.basket_categories": {"$match": "small_animal_dryfood"}}]},
                        {"$and": [{"context.owned": {"$match": "small_animal_cage"}}]}]}
    assert reasons_for(why((group, 3.4), ({"context.month": "2026-04"}, 1.3)), SKU) == [Reason("Sells in April", 1.3)]


LITTER = {"context.basket_categories": {"$match": "cat_litter"}}
CATS = {"context.customer.pets": {"$match": "cat"}}


@pytest.mark.parametrize("condition", [
    {"$not": LITTER},
    {"$not": {"$or": [LITTER, {"context.basket_categories": {"$match": "cat_dryfood"}}]}},
    {"$and": [{"$not": LITTER}]},
    {"context.basket_categories": {"$not": {"$match": "cat_litter"}}},
    {"context.last_order.basket_categories": {"$not": {"$match": "cat_litter"}}},
    {"$not": CATS},
    {"$and": [{"$not": CATS}]},
    {"context.pets_from_orders": {"$not": {"$match": "cat"}}},
    {"$not": {"context.month": "2026-04"}},
    {"context.month": {"$not": "2026-04"}},
    {"context.month": {"$gte": "2026-04"}},
    {"$on": [{"$not": LITTER}, {"context.basket_categories": {"$match": "cat_dryfood"}}]},   # "A, given B"
    {"$on": [{"context.month": "2026-04"}, {"just_bought": False}]},
    {"$near": [LITTER]},                                                                     # an operator we don't know
    {"context.basket_categories": {"$near": "cat_litter"}},
])
def test_only_what_is_there_is_a_reason(condition):
    # "No litter in the cart" is not "Goes with your cart", and it must not fail the card's other reasons.
    assert reasons_for(why((condition, 3.4), ({"context.month": "2026-04"}, 1.3)), SKU) == [Reason("Sells in April", 1.3)]


def test_an_unknown_operator_is_logged_and_a_known_one_is_not(caplog):
    with caplog.at_level("ERROR"):
        reasons_for(why(({"$and": [{"$not": LITTER}, {"context.month": {"$gte": "2026-04"}}]}, 2.0),), SKU)
        assert caplog.records == []

        reasons_for(why(({"$on": [{"$near": [LITTER]}, LITTER]}, 2.0),), SKU)

    [record] = caplog.records
    assert "unknown operator $near" in record.getMessage()


@pytest.mark.parametrize("condition, label", [
    (LITTER, "Goes with your cart"), ({"$and": [LITTER]}, "Goes with your cart"), ({"$or": [LITTER]}, "Goes with your cart"),
    (CATS, "Fits your pets"), ({"context.month": {"$has": "2026-04"}}, "Sells in April"),
])
def test_a_present_value_or_word_is_a_reason_in_each_encoding(condition, label):
    assert reasons_for(why((condition, 2.0),), SKU) == [Reason(label, 2.0)]


def test_just_bought_is_never_a_reason():
    # The grid asks every product as "not just bought"; that's how it asks, not why.
    reasons = reasons_for(why(({"just_bought": False}, 1.9), ({"context.month": "2026-04"}, 1.5)), SKU)

    assert [r.label for r in reasons] == ["Sells in April"]


def test_a_condition_the_grid_does_not_send_fails_loudly():
    # The owned kit left the grid's `where` (ADR 0033, 2026-10-21); seeing it in `$why` means
    # the query changed under the reasons. (The customer is a known condition: the identity experiment.)
    with pytest.raises(AitoError, match="Unexpected"):
        reasons_for(why(({"context.owned": "small_animal_cage"}, 2.0),), SKU)


def test_a_product_aito_knows_only_by_its_features_has_no_reasons():
    # Too few impressions of its own: only the link prior, no lift to break down.
    thin = {"type": "product", "factors": [
        {"type": "baseP", "proposition": {"purchased": True}, "value": 0.105},
        {"type": "hitLinkPropositionLift", "proposition": {"product_sku": {"$has": SKU}}, "value": 1.6}]}

    assert reasons_for(thin, SKU) == []


def test_an_unknown_proposition_raises_rather_than_being_dropped():
    with pytest.raises(AitoError, match="Unexpected"):
        reasons_for(why(({"customer_lifestyle": "premium"}, 1.5)), SKU)   # a hidden trait must never appear


def test_the_declared_pets_are_a_reason():
    pets = {"$and": [{"context.customer.pets": {"$match": "small_animal"}}]}
    assert reasons_for(why((pets, 1.8)), SKU) == [Reason("Fits your pets", 1.8)]


def test_pets_read_from_earlier_orders_are_a_reason_of_their_own():
    # A household with no pet profile, or one that declined tracking (ADR 0045),
    # is matched on `context.pets_from_orders`, which used to fail the whole Shop.
    from src.shop_reasons import PETS_FROM_ORDERS

    reasons = reasons_for(why(({"context.pets_from_orders": {"$and": [{"$match": "cat"}]}}, 1.6)), SKU)

    assert reasons == [Reason(PETS_FROM_ORDERS, 1.6)]


def test_the_customers_own_history_is_a_reason_when_the_query_names_them():
    reasons = reasons_for(why(({"context.customer": "CUST-00070"}, 1.8), ({"context.month": "2026-04"}, 1.3)), SKU)

    assert reasons == [Reason("Your own history", 1.8), Reason("Sells in April", 1.3)]


def test_the_chained_basket_paths_are_reasons_with_their_own_names():
    path = {"$and": [{"context.last_order.basket_categories": {"$match": "cat_litter"}}]}
    before = {"$and": [{"context.last_order.previous_order.basket_categories": {"$match": "cat_bowl"}}]}

    reasons = reasons_for(why((path, 1.6), (before, 1.3)), SKU)

    assert reasons == [Reason("Goes with your last order", 1.6), Reason("Goes with the order before", 1.3)]


def _card(sku: str, *reasons: Reason) -> ShopItem:
    return ShopItem(sku=sku, name=sku, brand="b", pet_type="dog", category="c", price_eur=1.0, p=0.4,
                    reasons=list(reasons), avg_rating=None, offer_pct=None, keeps_rule=True)


def test_own_history_is_hidden_when_every_card_carries_the_same_lift():
    # One lift on every card describes the shopper, not the product: a fish card and four dog treats all read x3.3.
    cards = [_card(f"sku{i}", Reason(YOURS, 3.3), Reason(PETS, 1.4)) for i in range(5)]

    shown = without_shared_own_history(cards)

    assert [[r.label for r in c.reasons] for c in shown] == [[PETS]] * 5


def test_own_history_stays_when_the_lift_differs_between_cards():
    cards = [_card("a", Reason(YOURS, 3.3)), _card("b", Reason(YOURS, 1.9))]

    assert without_shared_own_history(cards) == cards


def test_own_history_stays_when_a_card_lacks_it():
    cards = [_card("a", Reason(YOURS, 3.3)), _card("b")]

    assert without_shared_own_history(cards) == cards


def test_a_single_card_keeps_its_own_history_since_nothing_is_compared():
    cards = [_card("a", Reason(YOURS, 3.3))]

    assert without_shared_own_history(cards) == cards


def test_a_field_of_the_named_customer_is_never_a_reason():
    # P1 2026-12-18: ecommerce.aito.ai's grid (identity on, shopper paivi) answered 502 with
    # "Unexpected $why proposition: {"context.customer.sex": "female"}". The engine broke the
    # `context.customer` condition down into the customer's own fields. A person's attribute
    # (ADR 0044: no ranking conditions on `sex`) is never a reason on a card.
    reasons = reasons_for(why(({"context.customer.sex": "female"}, 1.4), ({"context.month": "2026-04"}, 1.3)), SKU)

    assert reasons == [Reason("Sells in April", 1.3)]


def test_one_card_with_an_unreadable_why_does_not_fail_the_grid(caplog):
    # A $why the reasons cannot read costs that card its chips, loudly logged; never the whole Shop.
    from src.shop_ranking import _item

    hit = {"sku": SKU, "name": "Fruit treat", "brand": "b", "pet_type": "small_animal", "category": "treats",
           "price_eur": 3.5, "avg_rating": 4.2, "tags": "fruit", "$p": 0.2,
           "$why": why(({"context.owned": "small_animal_cage"}, 2.0), ({"context.month": "2026-04"}, 1.3))}

    with caplog.at_level("ERROR"):
        item = _item(hit, {"context.month": "2026-04"}, None, None, False, ["small_animal"])

    assert item.reasons == []
    assert item.sku == SKU
    assert any("Unexpected $why proposition" in r.getMessage() and SKU in r.getMessage() for r in caplog.records)


def test_the_customers_own_pets_field_does_not_count_the_declared_pets_twice():
    # The engine can decompose the customer into `{"context.customer.pets": "small_animal"}` beside the declared
    # pets the query sends as `$match`es; "Fits your pets" is the declared lift, counted once.
    declared = {"$and": [{"context.customer.pets": {"$match": "small_animal"}}]}
    reasons = reasons_for(why((declared, 1.8), ({"context.customer.pets": "small_animal"}, 1.5)), SKU)

    assert reasons == [Reason(PETS, 1.8)]


@pytest.mark.parametrize("composite", [
    {"$and": [{"context.customer.sex": "female"}, {"context.month": "2026-04"}]},
    {"$or": [{"context.customer.loyalty_member": True}, {"context.basket_categories": {"$match": "cat_litter"}}]},
    {"$not": {"context.customer.sex": "male"}},
])
def test_a_condition_on_the_customers_own_fields_is_never_a_reason_even_inside_a_composite(composite):
    # Handled by the label rule itself, not by the grid's catch, and never folded into the cart or the month.
    assert reasons_for(why((composite, 2.0), ({"context.month": "2026-04"}, 1.3)), SKU) == [Reason("Sells in April", 1.3)]

"""The Shop's suggestions (src/shop_suggestions.py), against a fake Aito."""

import pytest

from src.shop_suggestions import get_suggestions

PRODUCTS = {
    "SKU-CAGE": {"sku": "SKU-CAGE", "name": "Tassuliini Cage", "brand": "Tassuliini", "pet_type": "small_animal"},
    "SKU-FOOD": {"sku": "SKU-FOOD", "name": "PetNord Hamster Mix Food 1kg", "brand": "PetNord", "pet_type": "small_animal"},
    "SKU-HIDE": {"sku": "SKU-HIDE", "name": "Tassuliini Hideout", "brand": "Tassuliini", "pet_type": "small_animal"},
    "SKU-W": {"sku": "SKU-W", "name": "PetNord Exercise Wheel", "brand": "PetNord", "pet_type": "small_animal"},
}


class FakeAito:
    def __init__(self, orders):
        self.orders = orders
        self.predicts: list[dict] = []

    def search(self, table, *, where, limit=10, **_):
        if table == "orders":
            return {"hits": self.orders, "total": len(self.orders)}
        return {"hits": [PRODUCTS.get(s, {"sku": s, "name": f"Name {s}", "brand": "B", "pet_type": "x"})
                         for s in where["sku"]["$or"]]}

    def predict_rows(self, population, predict_field, *, where=None, limit=10):
        self.predicts.append({"from": population, "where": where, "predict": predict_field})
        if predict_field == "skus.$feature":
            return {"hits": [{"feature": "SKU-FOOD", "$p": 0.41}, {"feature": "SKU-CAGE", "$p": 0.12}]}
        return {"hits": [
            {"sku": "SKU-W", "name": "PetNord Exercise Wheel", "brand": "PetNord", "$p": 0.25},
            {"sku": "SKU-H", "name": "Tassuliini Hideout", "brand": "Tassuliini", "$p": 0.30},
        ]}


# As the generator writes them: owned_before lists what earlier orders bought.
PAIVI_ORDERS = [
    {"order_id": "O1", "month": "2026-01", "skus": "SKU-CAGE SKU-FOOD", "owned_before": None},
    {"order_id": "O2", "month": "2026-02", "skus": "SKU-FOOD SKU-HIDE", "owned_before": "small_animal_cage"},
    {"order_id": "O3", "month": "2026-06", "skus": "SKU-FOOD", "owned_before": "small_animal_cage small_animal_hideout"},
]


def test_the_usual_basket_is_one_probability_per_product_from_the_shoppers_own_orders():
    fake = FakeAito(PAIVI_ORDERS)

    result = get_suggestions(fake, "paivi", "2026-04", [])

    usual_query = fake.predicts[0]
    # Her orders before April 2026, not the June one.
    assert usual_query["from"] == {"from": "orders", "where": {"order_id": {"$or": ["O1", "O2"]}}}
    assert usual_query["predict"] == "skus.$feature"
    # The cage is in her history but bought once: not part of the usual basket.
    assert [(s.sku, s.p) for s in result.usual] == [("SKU-FOOD", 0.41)]


def test_whats_next_conditions_on_everything_owned_and_skips_what_is_owned():
    fake = FakeAito(PAIVI_ORDERS)

    result = get_suggestions(fake, "paivi", "2026-04", [])

    next_query = fake.predicts[1]
    assert next_query["where"]["order_id.owned_before"] == {"$and": [
        {"$match": "small_animal_cage"}, {"$match": "small_animal_hideout"}]}
    assert result.owned == {"small_animal": ["cage", "hideout"]}
    # The hideout scores higher, but she owns one; the wheel is next.
    assert [s.sku for s in result.next_for_pet] == ["SKU-W"]


def test_a_kit_item_in_the_cart_counts_as_owned():
    fake = FakeAito(PAIVI_ORDERS)

    result = get_suggestions(fake, "paivi", "2026-04", ["SKU-W"])

    # The wheel in the cart is asked as owned, and isn't offered again.
    assert {"$match": "small_animal_exercise_wheel"} in fake.predicts[1]["where"]["order_id.owned_before"]["$and"]
    assert "SKU-W" not in [s.sku for s in result.next_for_pet]


def test_the_usual_basket_leaves_out_what_is_already_in_the_cart():
    result = get_suggestions(FakeAito(PAIVI_ORDERS), "paivi", "2026-04", ["SKU-FOOD"])

    assert result.usual == []


def test_a_shopper_without_orders_gets_no_suggestions_and_is_told_why():
    result = get_suggestions(FakeAito([]), "paivi", "2026-04", [])

    assert result.no_history and result.usual == [] and result.next_for_pet == []


def test_whats_next_says_nothing_when_only_noise_is_left():
    fake = FakeAito(PAIVI_ORDERS)
    real = fake.predict_rows
    fake.predict_rows = lambda population, field, where=None, limit=10: (
        real(population, field, where=where, limit=limit) if field == "skus.$feature"
        else {"hits": [{"sku": "SKU-T", "name": "Tassuliini Tunnel", "brand": "Tassuliini", "$p": 0.005}]})

    assert get_suggestions(fake, "paivi", "2026-04", []).next_for_pet == []


def test_a_month_before_any_order_has_no_history_yet():
    assert get_suggestions(FakeAito(PAIVI_ORDERS), "paivi", "2025-12", []).no_history


def test_a_month_outside_the_data_is_refused():
    # 2030 would answer "no orders yet" from no data at all; say so instead.
    with pytest.raises(ValueError, match="2024-05 to 2026-04"):
        get_suggestions(FakeAito(PAIVI_ORDERS), "paivi", "2030-01", [])


def test_next_for_the_kit_shows_a_name_once_at_its_highest_skus_probability():
    # Päivi owns a cage only: two SKUs named "Tassuliini Hideout" come next, at 15 % and 13 %.
    orders = [{"order_id": "O1", "month": "2026-01", "skus": "SKU-CAGE SKU-FOOD", "owned_before": None}]
    fake = FakeAito(orders)
    real = fake.predict_rows
    fake.predict_rows = lambda population, field, where=None, limit=10: (
        real(population, field, where=where, limit=limit) if field == "skus.$feature"
        else {"hits": [{"sku": "SKU-PT-0563", "name": "Tassuliini Hideout", "brand": "Tassuliini", "$p": 0.15},
                       {"sku": "SKU-PT-0564", "name": "Tassuliini Hideout", "brand": "Tassuliini", "$p": 0.133},
                       {"sku": "SKU-W", "name": "PetNord Exercise Wheel", "brand": "PetNord", "$p": 0.093}]})

    result = get_suggestions(fake, "paivi", "2026-04", [])

    assert [(s.sku, s.p, s.same_name_skus) for s in result.next_for_pet] == [
        ("SKU-PT-0563", 0.15, ["SKU-PT-0564"]), ("SKU-W", 0.093, [])]

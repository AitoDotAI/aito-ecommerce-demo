"""Search in the Shop (src/shop_search.py), against a fake Aito."""

import random

import pytest

from src.shop_search import RANKED, search_shop, with_other_forms
from tests.fake_shop_aito import FakeShopAito, product
from tests.shop_ranked_twice import ranked_twice


def test_only_products_whose_name_matches_are_ranked_for_the_shopper():
    # SKU-N matches no query word ($score 1.0): it isn't a result, however likely.
    fake = FakeShopAito([product("SKU-N", 0.9), product("SKU-A", 0.3), product("SKU-B", 0.2)],
                        text_scores={"SKU-N": 1.0, "SKU-A": 50.0, "SKU-B": 50.0})

    found = search_shop(fake, "helena", "2026-04", [], "dental")

    assert fake.recommends[0]["product_sku"] == {"$or": ["SKU-A", "SKU-B"]}
    assert [i.sku for i in found.items] == ["SKU-A", "SKU-B"]


def test_results_are_ranked_by_purchase_probability_times_text_match():
    # SKU-B is less likely bought, but its name matches the words far better.
    fake = FakeShopAito([product("SKU-A", 0.3), product("SKU-B", 0.2)],
                        text_scores={"SKU-A": 10.0, "SKU-B": 100.0}, last_order="SKU-X")

    found = search_shop(fake, "helena", "2026-04", [], "fresh breath")

    assert [i.sku for i in found.items] == ["SKU-B", "SKU-A"]


def test_a_result_bought_last_order_is_reasked_and_falls():
    fake = FakeShopAito([product("SKU-A", 0.3), product("SKU-B", 0.2)],
                        text_scores={"SKU-A": 10.0, "SKU-B": 100.0}, last_order="SKU-B", reasked_p=0.02)

    found = search_shop(fake, "helena", "2026-04", [], "fresh breath")

    # 0.02 × 100 < 0.3 × 10: just bought, it drops below the weaker text match.
    assert [(i.sku, i.p_if_new) for i in found.items] == [("SKU-A", None), ("SKU-B", 0.2)]


def test_another_pets_product_in_search_never_reads_fits_your_pets():
    # Helena declares a cat. A dog treat can match her words, and the cat
    # condition can lift it on a handful of impressions; that isn't a fit.
    fake = FakeShopAito([product("SKU-D", 0.3, pet_type="dog", reason=("context.customer.pets", {"$and": [{"$match": "cat"}]}, 2.4)),
                         product("SKU-C", 0.2, pet_type="cat", reason=("context.customer.pets", {"$and": [{"$match": "cat"}]}, 2.4))],
                        text_scores={"SKU-D": 10.0, "SKU-C": 10.0})

    found = search_shop(fake, "helena", "2026-04", [], "dental")

    assert {i.sku: [r.label for r in i.reasons] for i in found.items} == {
        "SKU-D": [], "SKU-C": ["Fits your pets"]}


def test_the_grids_context_and_rule_apply_to_search():
    fake = FakeShopAito([product("SKU-A", 0.3)], text_scores={"SKU-A": 10.0, "SKU-C": 10.0})

    search_shop(fake, "janne", "2026-04", ["SKU-C"], "food")

    where = fake.recommends[0]
    assert {"product_sku.name": {"$match": "Grain"}} in where["$or"]
    assert "context.basket" not in where and where["context.basket_categories"]["$and"]
    assert where["product_sku"] == {"$or": ["SKU-A"]}     # the cart's own item isn't a result


def test_a_query_no_product_name_matches_says_so_and_returns_nothing():
    fake = FakeShopAito([product("SKU-A", 0.9)], text_scores={"SKU-A": 1.0})

    found = search_shop(fake, "helena", "2026-04", [], "zzz")

    assert (found.text_matched, found.items) == (False, [])
    assert fake.recommends == []
    assert found.last_query["body"]["from"] == "products"   # the page shows the query that found nothing


@pytest.mark.parametrize("typed, asked", [
    ("treat", "treat treats"), ("treats", "treats treat"),                  # td-20261227142632345041: "treat" found nothing
    ("Dog", "Dog dogs"), ("toy", "toy toys"),
    ("puppy", "puppy puppies"), ("puppies", "puppies puppy"),
    ("brush", "brush brushes"), ("brushes", "brushes brush"), ("box", "box boxes"),
    ("harness", "harness harnesses"),                                       # a singular that ends in s keeps it
    ("dog treats", "dog treats dogs treat"),
    ("stick sticks", "stick sticks"),                                       # both typed: nothing to add
    ("grain-free 15kg xl", "grain-free 15kg xl grains frees"),              # not a number, nor two letters
    ("koiranruoka ä", "koiranruoka ä koiranruokas"), ("!?", "!?"),
])
def test_each_word_is_asked_for_in_its_singular_and_plural(typed, asked):
    assert with_other_forms(typed) == asked


def test_a_search_asks_for_both_forms_and_reports_the_words_as_typed():
    fake = FakeShopAito([product("SKU-A", 0.3)], text_scores={"SKU-A": 10.0})

    found = search_shop(fake, "helena", "2026-04", [], "treat")

    assert found.query == "treat"
    assert fake.name_queries == ["treat treats"]


def test_an_empty_query_is_refused():
    with pytest.raises(ValueError, match="at least one word"):
        search_shop(FakeShopAito([]), "helena", "2026-04", [], "  ")


def test_skus_that_share_a_name_show_as_one_result():
    fake = FakeShopAito([product("SKU-A", 0.3, name="Fruit Drops 100g"), product("SKU-B", 0.25, name="Fruit Drops 100g"),
                         product("SKU-C", 0.2, name="Hay Sticks")],
                        text_scores={"SKU-A": 10.0, "SKU-B": 10.0, "SKU-C": 10.0}, last_order="SKU-X")

    found = search_shop(fake, "helena", "2026-04", [], "treats")

    assert [(i.sku, i.same_name_skus) for i in found.items] == [("SKU-A", ["SKU-B"]), ("SKU-C", [])]


def matching(count: int, seed: int = 0) -> FakeShopAito:
    """`count` products a search names, with tied chances and tied text scores among them."""
    rng = random.Random(seed)
    skus = [f"SKU-{i}" for i in range(count)]
    ranked = sorted((product(sku, rng.choice([0.05, 0.1, 0.2, 0.3])) for sku in skus), key=lambda h: -h["$p"])
    return FakeShopAito(ranked, text_scores={sku: rng.choice([10.0, 20.0, 40.0]) for sku in skus}, last_order="SKU-0 SKU-X")


def test_a_search_that_names_few_products_asks_aito_to_rank_once():
    # Every match is asked for its reasons anyway, so a first ranking would choose nothing.
    fake = matching(RANKED)

    found = search_shop(fake, "helena", "2026-04", [], "wheel")

    assert len(fake.recommends) == 1
    assert found.last_query["body"]["where"] == fake.recommends[0]     # the page shows the query that ranked


def test_a_search_that_names_more_products_ranks_them_all_before_asking_for_reasons():
    fake = matching(RANKED + 1)

    search_shop(fake, "helena", "2026-04", [], "food")

    assert [len(where["product_sku"]["$or"]) for where in fake.recommends] == [RANKED + 1, RANKED]


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize("count", [1, 2, 9, RANKED])
def test_ranking_once_shows_the_same_results_in_the_same_order_as_ranking_twice(count, seed):
    fake = matching(count, seed)

    found = search_shop(fake, "helena", "2026-04", [], "wheel")

    assert found.items == ranked_twice(fake, "helena", "2026-04", fake.text_scores)

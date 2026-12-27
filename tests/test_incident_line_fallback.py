"""The recalled line (E1) falls back deterministically when a seed's catalogue has too few grain-free salmon dog dry foods
(td-20261223085859492481: the generator refused 4 of 7 seeds with "incident line dog/dry-food/None/('Salmon',) has 2 SKUs, need 3").

The rule: the Salmon SKUs are the line; ONLY when there are fewer than three, it is topped up in SKU order with other grain-free dog dry
foods, and at least one grain-free dog dry food must stay outside the line (E1's trust effect moves "any OTHER grain-free dog dry food").
A catalogue with three Salmon SKUs gets exactly the line it got before, so every seed that generated before generates the same bytes.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from data import incidents


@dataclass(frozen=True)
class P:
    sku: str
    name: str
    pet_type: str
    category: str
    brand: str
    dietary: str | None = None


def _others() -> list[P]:
    """The three quiet incidents' lines, each thick enough, so only E1 is under test."""
    return [
        *[P(f"SKU-W{i}", f"Sheba Beef Cat Food {i}00g", "cat", "wet-food", "Sheba") for i in range(3)],
        *[P(f"SKU-T{i}", f"PetNord Dog Treat {i}", "dog", "treats", incidents.HOUSE_LABEL) for i in range(3)],
        *[P(f"SKU-H{i}", f"PetNord Hamster Mix Food {i}kg", "small_animal", "dry-food", incidents.HOUSE_LABEL) for i in range(3)],
    ]


def _gf(sku: str, name: str) -> P:
    return P(sku, name, "dog", "dry-food", "Acme", "grain-free")


def test_three_salmon_skus_are_the_line_exactly_as_before():
    cat = [_gf("SKU-01", "Acme Salmon Dog Food 1kg"), _gf("SKU-02", "Acme Salmon Dog Food 2kg"), _gf("SKU-03", "Acme Salmon Dog Food 3kg"),
           _gf("SKU-04", "Acme Lamb Dog Food 1kg"), *_others()]
    e1 = incidents.plan(cat)[0]
    assert e1.skus == frozenset({"SKU-01", "SKU-02", "SKU-03"})


def test_fewer_than_three_salmon_are_topped_up_in_sku_order_with_other_grain_free_dog_dry_food():
    cat = [_gf("SKU-05", "Acme Salmon Dog Food 1kg"), _gf("SKU-02", "Acme Salmon Dog Food 2kg"),
           _gf("SKU-09", "Acme Lamb Dog Food 1kg"), _gf("SKU-03", "Acme Turkey Dog Food 1kg"), _gf("SKU-07", "Acme Beef Dog Food 1kg"), *_others()]
    e1 = incidents.plan(cat)[0]
    assert e1.skus == frozenset({"SKU-05", "SKU-02", "SKU-03"})          # both Salmon, then the lowest other SKU
    assert len(e1.names) == 3                                            # every SKU of the line gets its house-label name


def test_the_fallback_keeps_at_least_one_grain_free_dog_dry_food_outside_the_line():
    cat = [_gf("SKU-01", "Acme Salmon Dog Food 1kg"), _gf("SKU-02", "Acme Lamb Dog Food 1kg"), _gf("SKU-03", "Acme Beef Dog Food 1kg"), *_others()]
    with pytest.raises(AssertionError, match="outside"):
        incidents.plan(cat)


def test_too_few_grain_free_dog_dry_foods_still_fail_loudly():
    cat = [_gf("SKU-01", "Acme Salmon Dog Food 1kg"), _gf("SKU-02", "Acme Lamb Dog Food 1kg"), *_others()]
    with pytest.raises(AssertionError):
        incidents.plan(cat)


def test_the_quiet_lines_are_unchanged_they_still_need_three():
    cat = [_gf("SKU-01", "Acme Salmon Dog Food 1kg"), _gf("SKU-02", "Acme Salmon Dog Food 2kg"), _gf("SKU-03", "Acme Salmon Dog Food 3kg"),
           _gf("SKU-04", "Acme Lamb Dog Food 1kg"), *[p for p in _others() if not p.sku.startswith("SKU-W2")]]
    with pytest.raises(AssertionError, match="Sheba"):
        incidents.plan(cat)

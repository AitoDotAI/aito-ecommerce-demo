"""N_CUSTOMERS (Retention euro prereg, option B): the default stays the demo's 3,000 and never reaches the overflow
names; 4,500 gives 4,500 customers with unique ids and unique names. The byte-for-byte proof of the default is
test_generation_is_byte_stable.py."""

from __future__ import annotations

import random
import re

import pytest

import data.generate_fixtures as generator

MIDDLE_INITIAL = re.compile(r"^\S+ [A-Z]\. \S+$")


@pytest.fixture(autouse=True)
def _fresh_overflow(monkeypatch):
    monkeypatch.setattr(generator, "_OVERFLOW", [])


def test_the_default_is_the_demos_3000_and_draws_no_overflow_name():
    assert generator.N_CUSTOMERS == 3000
    customers = generator.gen_customers(random.Random(42))
    assert len(customers) == 3000
    assert not [c.name for c in customers if MIDDLE_INITIAL.match(c.name)]
    assert generator._OVERFLOW == []                    # never even built


def test_4500_customers_have_unique_ids_and_unique_names(monkeypatch):
    monkeypatch.setattr(generator, "N_CUSTOMERS", 4500)
    customers = generator.gen_customers(random.Random(42))
    assert len(customers) == 4500
    assert len({c.customer_id for c in customers}) == 4500
    assert len({c.name for c in customers}) == 4500
    assert any(MIDDLE_INITIAL.match(c.name) for c in customers)   # the deck ran out and the overflow took over


def test_the_first_3000_customers_do_not_change_when_more_are_asked_for(monkeypatch):
    base = generator.gen_customers(random.Random(42))
    monkeypatch.setattr(generator, "N_CUSTOMERS", 4500)
    more = generator.gen_customers(random.Random(42))
    assert [(c.customer_id, c.name, c.segment) for c in more[:3000]] == [(c.customer_id, c.name, c.segment) for c in base]

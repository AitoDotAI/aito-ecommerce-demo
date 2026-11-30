"""M2 overpriced low sellers and M3 dead products (misplaced-promotions-prereg.md, amendment 2)."""

import dataclasses
import random

import data.generate_fixtures as generator
from data import catalogue_events, lifecycle, planted_switches


def _plan(seed: int = 42):
    products = generator.gen_products(random.Random(seed))
    promotions = lifecycle.plan_promotions(random.Random(seed + 27), products, generator._MONTH_WINDOW)
    events = catalogue_events.plan_catalogue_events(random.Random(seed + 32), products, generator._MONTH_WINDOW, promotions.mispriced)
    return products, promotions, events


def test_the_switches_are_on():
    assert planted_switches.ON["M2"] is True and planted_switches.ON["M3"] is True


def test_low_sellers_are_drawn_apart_from_every_other_planted_set():
    products, promotions, events = _plan()
    low = lifecycle.plan_low_sellers(42, products, promotions, events.launch_month, catalogue_events.DEMO_ANCHORS)
    assert len(low.overpriced) == lifecycle.N_OVERPRICED == 10 and len(low.dead) == lifecycle.N_DEAD == 10
    assert not set(low.overpriced) & low.dead
    taken = promotions.mispriced | lifecycle.plan_misplaced(42, promotions) | catalogue_events.DEMO_ANCHORS | set(events.launch_month)
    assert not (set(low.overpriced) | low.dead) & taken
    assert all(1.35 <= k <= 1.55 for k in low.overpriced.values())
    # own RNGs: the same every time, and independent of the switches
    assert lifecycle.plan_low_sellers(42, products, promotions, events.launch_month, catalogue_events.DEMO_ANCHORS) == low


def test_the_odds_of_an_overpriced_and_a_dead_product():
    _, promotions, _ = _plan()
    promotions = dataclasses.replace(promotions, overpriced={"SKU-O": 1.5}, dead=frozenset({"SKU-D"}),
                                     elasticity={**promotions.elasticity, "SKU-O": -1.5})
    click, odds = generator._low_seller_odds(promotions, "SKU-O")
    assert abs(odds - 1.5 ** -1.5) < 1e-12 and abs(click - 1.5 ** -0.5) < 1e-12
    assert generator._low_seller_odds(promotions, "SKU-D") == (lifecycle.DEAD_ODDS, lifecycle.DEAD_ODDS) == (0.15, 0.15)
    assert generator._low_seller_odds(promotions, "SKU-ANY") == (1.0, 1.0)


def test_the_markup_raises_the_list_price_from_the_start():
    products, _, events = _plan()
    p = products[0]
    original = events.original_list[p.sku]
    generator._apply_markups(products, events, {p.sku: 1.4})
    assert events.original_list[p.sku] == round(original * 1.4, 2)
    assert events.raised_since(p.sku, generator._MONTH_WINDOW[0]) == 1.0  # a level, not a rise
    assert p.price_eur == events.list_price(p.sku, generator._MONTH_WINDOW[-1])

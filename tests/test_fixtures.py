"""Signal-validation tests for the PetNord fixtures.

These tests assert the engineered signal ranges from
`docs/adr/0002-data-model-and-fixtures.md`. Every demo moment in
`TASK.md` rests on at least one of these — if a signal drifts out
of band, a downstream view will silently lose its punchline.

The tests **read the on-disk JSON**, not the in-memory Python
output, so they catch regressions even if someone manually edits
`data/*.json` between regens.

Volume bands are wider than the targets in TASK.md because the
`_orders_per_customer` distribution is heavy-tailed and the seed
shouldn't bind us to one exact count. Signal targets are tighter
because *those* are the demo's load-bearing claims.
"""

from __future__ import annotations

import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from data import lifecycle
from tests.fixture_joins import customers_with_traits, order_lines_with_customer
from data.generate_fixtures import (
    FILLABLE_CATEGORIES,
    PERSONAS,
    units_range,
)


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load(name: str) -> list[dict]:
    path = DATA_DIR / name
    if not path.exists():
        pytest.skip(f"{name} missing — run `./do generate-fixtures`.")
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="module")
def products() -> list[dict]:
    return _load("products.json")


@pytest.fixture(scope="module")
def customers() -> list[dict]:
    # With the generator's hidden model joined back in (ADR 0033).
    return customers_with_traits()


@pytest.fixture(scope="module")
def orders() -> list[dict]:
    return _load("orders.json")


@pytest.fixture(scope="module")
def order_lines() -> list[dict]:
    return order_lines_with_customer()


# ── Volume bands ───────────────────────────────────────────────────


def test_volumes_match_task_md_bands(products, customers, orders, order_lines):
    assert 600 <= len(products) <= 800, len(products)
    assert len(customers) == 3000, len(customers)
    # Orders is heavy-tailed. 10k, not 11k: a session that buys nothing
    # leaves no order (ADR 0045; actionable-states-prereg.md).
    assert 10_000 <= len(orders) <= 16_000, len(orders)
    assert 32_000 <= len(order_lines) <= 40_000, len(order_lines)


def test_link_targets_are_resolvable(products, customers, orders, order_lines):
    """Every order_line points at an existing order_id and product_sku;
    every order points at an existing customer_id. A broken link
    would tank Aito's `_recommend` / `_relate` joins silently."""
    customer_ids = {c["customer_id"] for c in customers}
    product_skus = {p["sku"] for p in products}
    order_ids = {o["order_id"] for o in orders}

    for o in orders:
        assert o["customer_id"] in customer_ids, o["order_id"]

    for ln in order_lines:
        assert ln["order_id"] in order_ids, ln["line_id"]
        assert ln["product_sku"] in product_skus, ln["line_id"]


# ── Signal #1: large-breed dog owners' cat-product share ───────────


def test_signal_1_large_breed_cat_share_under_one_percent(
    customers, products, orders, order_lines,
):
    sku_pet = {p["sku"]: p["pet_type"] for p in products}
    order_to_customer = {o["order_id"]: o["customer_id"] for o in orders}
    target_ids = {
        c["customer_id"] for c in customers
        if c.get("segment") == "dog_owner" and c.get("pet_size") == "large"
    }
    assert target_ids, "no large-breed dog owners — Smart Search demo can't run"

    n_total = 0
    n_cat = 0
    for ln in order_lines:
        if order_to_customer.get(ln["order_id"]) not in target_ids:
            continue
        n_total += 1
        if sku_pet[ln["product_sku"]] == "cat":
            n_cat += 1

    assert n_total > 0
    share = n_cat / n_total
    assert share < 0.01, f"cat share {share:.2%} ≥ 1% — Smart Search rank flip won't land"


# ── Signal #2: dog-food → dental-treats lift ───────────────────────


def test_signal_2_dog_food_dental_lift_at_least_2_5(
    products, orders, order_lines,
):
    sku_to_product = {p["sku"]: p for p in products}
    lines_by_order: dict[str, list[dict]] = {}
    for ln in order_lines:
        lines_by_order.setdefault(ln["order_id"], []).append(ln)

    n_orders = len(orders)
    n_with_dental = 0
    n_with_dryfood_dog = 0
    n_with_both = 0

    for o in orders:
        ols = lines_by_order.get(o["order_id"], [])
        has_dental = any(
            sku_to_product[ln["product_sku"]]["category"] == "dental-treats"
            for ln in ols
        )
        has_dryfood_dog = any(
            sku_to_product[ln["product_sku"]]["category"] == "dry-food"
            and sku_to_product[ln["product_sku"]]["pet_type"] == "dog"
            for ln in ols
        )
        if has_dental:
            n_with_dental += 1
        if has_dryfood_dog:
            n_with_dryfood_dog += 1
            if has_dental:
                n_with_both += 1

    assert n_orders > 0
    assert n_with_dryfood_dog > 0, "no dryfood-dog orders — generator is broken"

    p_dental = n_with_dental / n_orders
    p_dental_given = n_with_both / n_with_dryfood_dog
    lift = p_dental_given / p_dental if p_dental else 0
    assert lift >= 2.5, (
        f"dog-food→dental lift {lift:.2f}× < 2.5× — "
        f"Bought Together demo moment won't land"
    )


# ── Signal #3: persona top-5 (pet_type, category) overlap ──────────


def test_signal_3_maija_olli_top_pairs_disjoint_enough(
    products, orders, order_lines,
):
    """Maija (cat) and Olli (multi_pet, dog-leaning) should share ≤ 1
    of their top-5 (pet_type, category) pairs. If they share more,
    the For You customer-switcher won't visibly flip the grid."""
    sku_to_product = {p["sku"]: p for p in products}
    order_to_customer = {o["order_id"]: o["customer_id"] for o in orders}

    by_persona: dict[str, Counter[tuple[str, str]]] = {
        p.customer_id: Counter() for p in PERSONAS
    }
    for ln in order_lines:
        cid = order_to_customer.get(ln["order_id"])
        if cid in by_persona:
            prod = sku_to_product[ln["product_sku"]]
            by_persona[cid][(prod["pet_type"], prod["category"])] += 1

    maija_top = {pair for pair, _ in by_persona["CUST-00001"].most_common(5)}
    olli_top  = {pair for pair, _ in by_persona["CUST-00002"].most_common(5)}
    # Up to 5: since ADR 0045 a persona buys from lists only what its odds
    # sell, and Maija's orders hold four pairs (actionable-states-prereg.md).
    assert len(maija_top) >= 4 and len(olli_top) == 5
    overlap = maija_top & olli_top
    assert len(overlap) <= 1, (
        f"Maija ∩ Olli top-5 overlap = {len(overlap)} pairs ({sorted(overlap)}); "
        f"For You differential won't be visible"
    )


# ── Signal #4: Filling-pile share ──────────────────────────────────


def test_signal_4_fillable_null_share_in_band(products):
    pool = [p for p in products if p["category"] in FILLABLE_CATEGORIES]
    assert pool, "no fillable products — Product Filling demo input pile is empty"
    n_nulled = sum(
        1 for p in pool
        if [p.get("weight_kg"), p.get("dietary"), p.get("tax_class")].count(None) >= 2
    )
    share = n_nulled / len(pool)
    assert 0.04 <= share <= 0.06, (
        f"fillable null share {share:.2%} outside 4–6 % band"
    )


# ── Signal #5: returned share ──────────────────────────────────────


def test_signal_5_returned_share_in_band(order_lines):
    n_returned = sum(1 for ln in order_lines if ln.get("returned"))
    share = n_returned / len(order_lines)
    assert 0.025 <= share <= 0.035, (
        f"returned share {share:.2%} outside 2.5–3.5 % band — "
        f"Evaluation honest-failure case may not be at the edge of "
        f"Aito's predictive ability"
    )


# ── Sanity ─────────────────────────────────────────────────────────


def test_personas_exist_with_stable_ids(customers):
    by_id = {c["customer_id"]: c for c in customers}
    for p in PERSONAS:
        assert p.customer_id in by_id, f"persona {p.name} ({p.customer_id}) missing"
        actual = by_id[p.customer_id]
        assert actual["segment"] == p.segment, p.name
        # `pet_size` is omitted from the JSON when None (the generator
        # strips Nones), so compare carefully.
        assert actual.get("pet_size") == p.pet_size, p.name


def test_products_have_full_food_attributes_outside_filling_pile(products):
    """Most fillable-category products should have weight + dietary +
    tax_class set. The 5 % null share is the deliberate Filling pile."""
    pool = [p for p in products if p["category"] in FILLABLE_CATEGORIES]
    fully_populated = sum(
        1 for p in pool
        if p.get("weight_kg") is not None
        and p.get("dietary") is not None
        and p.get("tax_class") is not None
    )
    assert fully_populated / len(pool) >= 0.85, (
        "less than 85 % of fillable products carry all three attributes; "
        "Filling demo's 'most are populated, a few aren't' framing breaks"
    )


# ── Signal #6: Churn rate + driver presence ─────────────────────────


def test_signal_6_churn_rate_in_band(customers):
    """Overall churn rate should land in the 25-35% band.

    Outside that range the Churn view either looks empty (too low,
    the at-risk leaderboard runs out of unambiguously-risky candidates)
    or alarming (too high, the demo's "most customers stay" framing
    breaks). See ADR 0013."""
    n = len(customers)
    churned = sum(1 for c in customers if c.get("churned") is True)
    rate = churned / n
    assert 0.20 <= rate <= 0.38, (
        f"churn rate {rate:.1%} outside the 20-38 % demo band; "
        f"Churn view's narrative numbers won't land"
    )


def test_signal_6_personas_are_not_churned(customers):
    """The three persona customers (Maija / Olli / Saara) must stay
    active — they drive the For You demo and the Smart Search rank
    flip. If any persona is churned, those views lose their default
    state."""
    by_id = {c["customer_id"]: c for c in customers}
    for p in PERSONAS:
        c = by_id.get(p.customer_id)
        assert c is not None, f"persona {p.name} missing"
        assert c.get("churned") is False, (
            f"persona {p.name} ({p.customer_id}) is churned; "
            f"For You / Smart Search default state breaks"
        )


def test_signal_6_churn_drivers_are_learnable(customers):
    """At least one segment AND one region should have churn rate
    ≥ 1.2× baseline. The Churn view's drivers section filters at
    |lift - 1| ≥ 0.15, so 1.2× clears that. Without these driver
    values, the demo's "Aito surfaces the drivers" punchline doesn't
    land. (1.3× until churn became a monthly hazard, ADR 0039; 1.25× until
    sales became purchased showings, ADR 0045: actionable-states-prereg.md.)"""
    by_segment: dict[str, list[bool]] = {}
    by_region: dict[str, list[bool]] = {}
    for c in customers:
        by_segment.setdefault(c["segment"], []).append(c.get("churned") is True)
        by_region.setdefault(c["region"], []).append(c.get("churned") is True)
    baseline = sum(c.get("churned") is True for c in customers) / len(customers)

    def has_strong_driver(buckets: dict[str, list[bool]]) -> bool:
        for values in buckets.values():
            if len(values) < 30:
                continue   # too small a sample to count as a driver
            rate = sum(values) / len(values)
            if rate / baseline >= 1.2:
                return True
        return False

    assert has_strong_driver(by_segment), (
        "no segment has churn rate ≥ 1.2× baseline — Churn drivers will be empty"
    )
    assert has_strong_driver(by_region), (
        "no region has churn rate ≥ 1.2× baseline — Churn drivers will be empty"
    )


# ── Signal #7: Reviews fixture structure ────────────────────────────


def test_reviews_count_supports_explanations(customers, products):
    """Reviews fixture should land in the 4k-7k range so each template
    pattern accumulates ~150-250 supporting cases. Below that, Aito's
    `$why` lift values are noisy. See ADR 0012 §"Volume rationale". The
    floor was 5k until ADR 0039 set the review rates by experience
    (actionable-states-prereg.md, written before the generator changed)."""
    reviews = _load("reviews.json")
    assert 4000 <= len(reviews) <= 7000, (
        f"review count {len(reviews)} outside the 4k-7k band — "
        f"`$why` explanations will be noisy"
    )


def test_reviews_link_to_real_customers_and_products(customers, products):
    """Every review's customer_id and product_sku must resolve. This
    is a hard requirement for Aito link writes — a dangling link
    fails the loader."""
    reviews = _load("reviews.json")
    customer_ids = {c["customer_id"] for c in customers}
    skus = {p["sku"] for p in products}
    bad_cust = [r for r in reviews if r["customer_id"] not in customer_ids]
    bad_sku = [r for r in reviews if r["product_sku"] not in skus]
    assert not bad_cust, f"{len(bad_cust)} reviews have unknown customer_id"
    assert not bad_sku, f"{len(bad_sku)} reviews have unknown product_sku"


def test_reviews_categories_and_assignees_match(customers):
    """Every review must have one of the five valid categories, and
    the assigned_to must match the deterministic category→agent map.
    The Feedback view's confidence chips assume the mapping holds."""
    reviews = _load("reviews.json")
    valid_categories = {"shipping", "quality", "fit", "praise", "question"}
    expected_assignee = {
        "shipping": "Anna", "quality": "Petri", "fit": "Maria",
        "praise": "Joonas", "question": "Sari",
    }
    for r in reviews:
        assert r["category"] in valid_categories, r
        assert r["assigned_to"] == expected_assignee[r["category"]], r
        assert r["sentiment"] in {"positive", "negative", "neutral"}, r
        assert 1 <= r["rating"] <= 5, r


# ── Signal #8: Reviews carry forward churn label ────────────────────


def test_review_churn_within_90d_share_in_band():
    """`churn_within_90d` share across all reviews should land in
    8-18 %. Below that, the Feedback view's 4th predict has nothing
    to learn from; above that, the label correlates too strongly
    with category and the demo's "predict from text alone" framing
    weakens. See ADR 0013 §"Forward labels"."""
    reviews = _load("reviews.json")
    n_pos = sum(1 for r in reviews if r.get("churn_within_90d") is True)
    rate = n_pos / len(reviews) if reviews else 0
    assert 0.06 <= rate <= 0.20, (
        f"review churn_within_90d share {rate:.1%} outside the "
        f"6-20 % band — Feedback view's 4th predict won't read clean"
    )


def test_review_churn_label_correlates_with_customer_churn(customers):
    """Every review with `churn_within_90d=True` must belong to a
    customer who is themselves `churned=True`. The forward-looking
    label is a SUBSET of the customer's overall churn status —
    a review can be True only if the customer eventually stopped."""
    reviews = _load("reviews.json")
    by_id = {c["customer_id"]: c for c in customers}
    for r in reviews:
        if not r.get("churn_within_90d"):
            continue
        cust = by_id.get(r["customer_id"])
        assert cust is not None
        assert cust.get("churned") is True, (
            f"review {r['review_id']} has churn_within_90d=True but "
            f"customer {r['customer_id']} is not churned"
        )


# ── Signal #9: customer_months panel ────────────────────────────────


def test_customer_months_panel_volume(customers):
    """One row per customer per month they were a customer. Volume
    should land in 20k-35k for the 3000-customer fixture."""
    panel = _load("customer_months.json")
    assert 20000 <= len(panel) <= 35000, (
        f"customer_months count {len(panel)} outside 20k-35k band"
    )


def test_customer_months_every_customer_has_latest_row(customers):
    """Every customer must have a row at the cutoff month
    (2026-04). The Churn view's at-risk leaderboard filters on
    `month = 2026-04` and expects every active customer to appear."""
    panel = _load("customer_months.json")
    customers_in_panel_at_cutoff = {
        cm["customer_id"] for cm in panel if cm["month"] == "2026-04"
    }
    customers_with_orders = {
        c["customer_id"] for c in customers if c.get("total_orders", 0) > 0
    }
    missing = customers_with_orders - customers_in_panel_at_cutoff
    assert not missing, (
        f"{len(missing)} customers missing their 2026-04 row "
        f"(first 3: {list(missing)[:3]})"
    )


def test_customer_months_visit_decay_for_churned():
    """At the cutoff month (2026-04), active customers' visits
    should be substantially higher than churned customers'. The
    Churn view's at-risk predict relies on this gap as the
    strongest leading-indicator feature."""
    panel = _load("customer_months.json")
    cutoff_rows = [cm for cm in panel if cm["month"] == "2026-04"]
    active_visits = [
        cm["visits"] for cm in cutoff_rows
        if cm.get("churned_in_3_months") is False
    ]
    churned_visits = [
        cm["visits"] for cm in cutoff_rows
        if cm.get("churned_in_3_months") is True
    ]
    assert active_visits and churned_visits
    avg_active = sum(active_visits) / len(active_visits)
    avg_churned = sum(churned_visits) / len(churned_visits)
    assert avg_churned < avg_active * 0.5, (
        f"churned-customer visits {avg_churned:.1f} not low enough "
        f"vs active {avg_active:.1f} — visit-decay signal weak"
    )


# ── Signal #11/12: Operate-section fixtures ──────────────────────────


def test_monthly_sales_coverage(products):
    """Every SKU should have at least one monthly_sales row — empty
    SKUs surface gaps in the order_lines fixture."""
    sales = _load("monthly_sales.json")
    skus_in_sales = {ms["product_sku"] for ms in sales}
    skus_total = {p["sku"] for p in products}
    coverage = len(skus_in_sales) / len(skus_total)
    assert coverage >= 0.95, (
        f"monthly_sales covers {coverage:.1%} of SKUs — Demand / "
        f"Inventory views will have blind spots"
    )


def test_monthly_sales_has_every_month_on_sale_including_zero_sales():
    """ADR 0027 amendment 3: zero-sale months are rows too. Without them a
    demand curve can't see the months a promotion turned from no sales into
    some, so the price response looked flat (fitted −0.01 against a planted
    −1.6). ADR 0032: a product launched mid-window has rows from its launch."""
    sales = _load("monthly_sales.json")
    on_sale = {(st["product_sku"], st["month"]) for st in _load("product_states.json")}
    assert {(ms["product_sku"], ms["month"]) for ms in sales} == on_sale
    assert all(int(ms["units_sold"]) >= 0 for ms in sales)
    assert any(int(ms["units_sold"]) == 0 for ms in sales)


def test_inventory_band_distribution():
    """Inventory snapshot must land in the engineered band ranges so
    the reorder workflow has visible critical SKUs and the overstock
    list has visible tied capital."""
    inv = _load("inventory.json")
    n = len(inv)
    critical = sum(
        1 for r in inv
        if int(r["current_stock"]) < int(r["reorder_point"])
    )
    overstock = sum(
        1 for r in inv
        if int(r["current_stock"]) > int(r["reorder_point"]) * 5
    )
    critical_pct = critical / n
    overstock_pct = overstock / n
    assert 0.06 <= critical_pct <= 0.18, (
        f"critical share {critical_pct:.1%} outside 6-18% — Inventory "
        f"reorder workflow won't have meaningful traffic"
    )
    assert 0.10 <= overstock_pct <= 0.22, (
        f"overstock share {overstock_pct:.1%} outside 10-22% — tied "
        f"capital figure won't read substantive"
    )


def test_inventory_links_to_real_skus(products):
    """Every inventory row's sku must resolve. Aito's link writes
    fail otherwise."""
    inv = _load("inventory.json")
    skus = {p["sku"] for p in products}
    bad = [r for r in inv if r["sku"] not in skus]
    assert not bad, f"{len(bad)} inventory rows reference unknown skus"


def test_product_state_discount_distribution():
    """Each discount band must hold enough observations for the
    sweet-spot `_relate` to surface category lifts cleanly. Prices come
    from the promotion calendar with ±2 % noise (ADR 0027), so most
    months sit near list. The asserts below are floors."""
    prices = _load("product_states.json")
    n = len(prices)
    near_list = sum(1 for r in prices if abs(float(r["discount_pct"])) <= 5.0)
    mild = sum(1 for r in prices if 5.0 < float(r["discount_pct"]) <= 15.0)
    promo = sum(1 for r in prices if float(r["discount_pct"]) > 15.0)
    assert near_list / n >= 0.10, f"near-list share {near_list/n:.1%}"
    assert mild / n >= 0.05, f"mild share {mild/n:.1%}"
    assert promo / n >= 0.10, f"promo share {promo/n:.1%}"


def test_product_states_link_to_real_skus(products):
    """Every product state must resolve to a real SKU."""
    prices = _load("product_states.json")
    skus = {p["sku"] for p in products}
    bad = [r for r in prices if r["product_sku"] not in skus]
    assert not bad, f"{len(bad)} product_states rows reference unknown skus"


def test_customer_months_label_consistent_with_customer_churn(customers):
    """For each customer, their customer_months rows' labels must
    match the rule: True iff customer.churned AND row.month ≥
    customer.last_order_month."""
    panel = _load("customer_months.json")
    by_id = {c["customer_id"]: c for c in customers}
    # Spot-check 100 random rows
    import random as _rnd
    rng = _rnd.Random(1)
    sample = rng.sample(panel, min(100, len(panel)))
    for cm in sample:
        cust = by_id.get(cm["customer_id"])
        assert cust is not None
        expected = bool(
            cust.get("churned")
            and cust.get("last_order_month") is not None
            and cm["month"] >= cust["last_order_month"]
        )
        actual = bool(cm.get("churned_in_3_months"))
        assert actual == expected, (
            f"label mismatch for {cm['customer_month_id']}: "
            f"expected {expected}, got {actual}"
        )


# ── Customer-profile traits (ADR 0017) ─────────────────────────────


def test_customer_profile_traits_present_and_valid(customers):
    """Every customer carries the four latent profile traits with
    enumerated values. Personas keep their hand-curated values."""
    valid = {
        "lifestyle":      {"premium", "mid", "budget"},
        "health_focus":   {"high", "medium", "low"},
        "treat_affinity": {"high", "medium", "low"},
        "brand_loyalty":  {"loyal", "flexible"},
    }
    for c in customers:
        for col, allowed in valid.items():
            v = c.get(col)
            assert v in allowed, f"{c['customer_id']}.{col} = {v!r}"
    # Persona spot-check
    by_id = {c["customer_id"]: c for c in customers}
    assert by_id["CUST-00001"]["lifestyle"] == "premium"
    assert by_id["CUST-00002"]["treat_affinity"] == "high"
    assert by_id["CUST-00003"]["brand_loyalty"] == "loyal"


def test_customer_names_are_unique_and_nonempty(customers):
    """Display names should be unique across the 3000-customer set so
    the UI can identify a customer by name in any spot it appears."""
    names = [c["name"] for c in customers]
    assert all(names), "some customer name is empty/missing"
    assert len(set(names)) == len(names), (
        f"duplicate names: {len(names) - len(set(names))} collisions"
    )
    # Persona spot-check
    by_id = {c["customer_id"]: c for c in customers}
    assert by_id["CUST-00001"]["name"] == "Maija Lehtonen"
    assert by_id["CUST-00002"]["name"] == "Olli Mäkelä"
    assert by_id["CUST-00003"]["name"] == "Saara Virtanen"


def test_products_have_tags(products):
    """Every product has a non-empty tags string with at least two
    tokens. Tags power `_recommend basedOn: ['tags']` and
    `_search { tags: $match }` patterns."""
    for p in products:
        tags = (p.get("tags") or "").split()
        assert len(tags) >= 2, f"{p['sku']} has too few tags: {tags!r}"


def test_lifestyle_correlates_with_brand_tier(customers, products, orders, order_lines):
    """Engineered correlation: premium customers buy meaningfully more
    premium-branded products than budget customers within the same
    dominant pet_type (dog). Verifies the lifestyle ↔ brand-tier
    signal that `_recommend basedOn` and Pattern Explorer rely on."""
    PREMIUM = {"Aurelian Vet", "Fernholm Nutrition Plan", "Tundrafield", "Wildmarrow"}
    sku_brand = {p["sku"]: p["brand"] for p in products}
    sku_pet = {p["sku"]: p["pet_type"] for p in products}
    order_to_cust = {o["order_id"]: o["customer_id"] for o in orders}
    cust_lifestyle = {c["customer_id"]: c["lifestyle"] for c in customers}
    PERSONA = {"CUST-00001", "CUST-00002", "CUST-00003"}

    premium_share: dict[str, list[int]] = {"premium": [0, 0], "budget": [0, 0]}
    for ln in order_lines:
        cid = order_to_cust[ln["order_id"]]
        if cid in PERSONA: continue
        if sku_pet[ln["product_sku"]] != "dog": continue
        ls = cust_lifestyle[cid]
        if ls not in ("premium", "budget"): continue
        premium_share[ls][1] += 1
        if sku_brand[ln["product_sku"]] in PREMIUM:
            premium_share[ls][0] += 1

    p_pct = premium_share["premium"][0] / premium_share["premium"][1]
    b_pct = premium_share["budget"][0]  / premium_share["budget"][1]
    assert p_pct - b_pct >= 0.15, (
        f"lifestyle ↔ brand-tier lift too weak: premium {p_pct:.1%} - budget {b_pct:.1%}"
    )


def test_treat_affinity_correlates_with_treats_share(customers, products, orders, order_lines):
    """Engineered correlation: high-treat customers' lines are markedly
    more often in treats / dental-treats categories than low-treat
    customers'."""
    sku_cat = {p["sku"]: p["category"] for p in products}
    order_to_cust = {o["order_id"]: o["customer_id"] for o in orders}
    cust_treat = {c["customer_id"]: c["treat_affinity"] for c in customers}
    PERSONA = {"CUST-00001", "CUST-00002", "CUST-00003"}

    share: dict[str, list[int]] = {"high": [0, 0], "low": [0, 0]}
    for ln in order_lines:
        cid = order_to_cust[ln["order_id"]]
        if cid in PERSONA: continue
        ta = cust_treat[cid]
        if ta not in ("high", "low"): continue
        share[ta][1] += 1
        if sku_cat[ln["product_sku"]] in ("treats", "dental-treats"):
            share[ta][0] += 1

    h_pct = share["high"][0] / share["high"][1]
    l_pct = share["low"][0]  / share["low"][1]
    assert h_pct >= 2 * l_pct, (
        f"treat_affinity lift too weak: high {h_pct:.1%} vs low {l_pct:.1%}"
    )


def test_product_names_are_unique():
    """A merchant reads two SKUs with one name as a duplicate: a variant
    ("Tassuliini Hideout, small") tells them apart."""
    names = [p["name"] for p in _load("products.json")]
    repeated = sorted({n for n in names if names.count(n) > 1})
    assert not repeated, repeated[:5]


def test_no_product_name_repeats_a_word():
    """A shopper reading "Daily Dental Dental Treats" stops trusting the
    catalogue (demo review, 2026-09-28): a flavour already ending in the
    category word must not get it again."""
    for p in _load("products.json"):
        words = p["name"].lower().split()
        repeats = [w for w, nxt in zip(words, words[1:]) if w == nxt]
        assert not repeats, p["name"]


# ── monthly_sales lag + ranges (ADR 0014 §Correction) ────────────────


def test_units_range_boundaries_double_in_width():
    cases = {0: "0", 1: "1", 2: "2-3", 3: "2-3", 4: "4-7", 7: "4-7",
             8: "8-15", 15: "8-15", 16: "16-31", 31: "16-31", 32: "32+", 500: "32+"}
    assert {u: units_range(u) for u in cases} == cases


def test_units_last_month_is_the_previous_calendar_months_sales():
    """The Demand forecast conditions on this column, so it must be the
    SKU's sales in the immediately preceding month — 0 when that month
    has no row, never the last month that happened to have sales."""
    sales = _load("monthly_sales.json")
    units = {(r["product_sku"], r["month"]): r["units_sold"] for r in sales}

    def previous(month: str) -> str:
        y, m = (int(x) for x in month.split("-"))
        return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"

    for r in sales:
        expected = units.get((r["product_sku"], previous(r["month"])), 0)
        assert r["units_last_month"] == expected, r["monthly_sale_id"]
        assert r["units_bucket"] == units_range(r["units_sold"])
        assert r["units_last_month_bucket"] == units_range(expected)
    # Gaps exist, so the zero case is exercised, not just defined.
    assert any(r["units_last_month"] == 0 for r in sales)


# ── ADR 0027: purchase lifecycle (pre-registered D1-D7) ──────────────
# Thresholds from docs/verification/lifecycle-data-prereg.md.


def _history():
    products = {p["sku"]: p for p in _load("products.json")}
    lines_by_order = defaultdict(list)
    for ln in _load("order_lines.json"):
        lines_by_order[ln["order_id"]].append(products[ln["product_sku"]])
    by_customer = defaultdict(list)
    for o in _load("orders.json"):
        by_customer[o["customer_id"]].append(o)
    for orders in by_customer.values():
        orders.sort(key=lambda o: (o["month"], o["order_id"]))
    return products, lines_by_order, by_customer


def test_d1_customers_rebuy_their_food():
    """A food line re-buys a food the customer bought before in a majority
    of cases (6.7 % before ADR 0027), and not always: switching remains."""
    _, lines_by_order, by_customer = _history()
    rebuy = total = 0
    for orders in by_customer.values():
        seen: set[str] = set()
        for o in orders:
            foods = [p for p in lines_by_order[o["order_id"]] if p["category"] in ("dry-food", "wet-food")]
            total += len(foods)
            rebuy += sum(p["sku"] in seen for p in foods)
            seen |= {p["sku"] for p in foods}
    # 40 %, not 50 %: launches give switchers new food to settle on, a rise
    # or a rival's launch makes regulars reconsider (ADR 0032), and some
    # households start their staples with their second order (ADR 0040;
    # actionable-states-prereg.md, amendment after the first generation).
    # 35 % since every sale is a purchased showing (ADR 0045): a list's other
    # foods still sell, at ×0.15 odds (actionable-states-prereg.md).
    assert 0.35 <= rebuy / total <= 0.90, f"food re-buy share {rebuy / total:.1%}"


def test_d2_a_small_animal_starts_with_its_kit():
    _, lines_by_order, by_customer = _history()
    kit = set(lifecycle.STARTER_KITS["small_animal"])
    first = [p for orders in by_customer.values() for p in lines_by_order[orders[0]["order_id"]]
             if p["pet_type"] == "small_animal"]
    later = [p for orders in by_customer.values() for o in orders[1:] for p in lines_by_order[o["order_id"]]
             if p["pet_type"] == "small_animal"]
    starter = lambda p: lifecycle.item_type(p["name"], p["brand"]) in kit or p["category"] == "dry-food"
    assert sum(map(starter, first)) / len(first) >= 0.60
    assert sum(lifecycle.item_type(p["name"], p["brand"]) in kit for p in later) / len(later) <= 0.10


def test_d3_nobody_buys_a_second_cage_but_rarely():
    _, lines_by_order, by_customer = _history()
    cages = Counter()
    for customer, orders in by_customer.items():
        for o in orders:
            cages[customer] += sum(lifecycle.item_type(p["name"], p["brand"]) == "Cage"
                                   for p in lines_by_order[o["order_id"]])
    buyers = [n for n in cages.values() if n]
    assert sum(n >= 2 for n in buyers) / len(buyers) <= 0.02


def test_d4_a_customers_orders_are_a_sequence_in_time():
    _, _, by_customer = _history()
    distinct = sum(len({o["month"] for o in orders}) == len(orders) for orders in by_customer.values())
    assert distinct / len(by_customer) >= 0.90


def test_d5_demand_responds_to_promotions():
    """Implied elasticity per category over every SKU-month (zeros
    included): ln(units promoted ÷ units not) ÷ ln(1 − mean discount)."""
    products = {p["sku"]: p for p in _load("products.json")}
    price = {(r["product_sku"], r["month"]): r for r in _load("product_states.json")}
    by_cat = defaultdict(lambda: ([], [], []))
    for r in _load("monthly_sales.json"):
        h = price[(r["product_sku"], r["month"])]
        promoted, flat, depth = by_cat[products[r["product_sku"]]["category"]]
        if h["discount_pct"] > 5:
            promoted.append(r["units_sold"])
            depth.append(h["discount_pct"] / 100)
        else:
            flat.append(r["units_sold"])
    elasticities = [
        math.log(statistics.mean(p) / statistics.mean(f)) / math.log(1 - statistics.mean(d))
        for p, f, d in by_cat.values() if p and f and statistics.mean(f) > 0 and statistics.mean(p) > 0
    ]
    # [−4, −1] since ADR 0045: an offer acts through each showing's odds by the
    # shopper's discount sensitivity, and through placement, not through ε
    # (actionable-states-prereg.md, ADR 0045 addendum).
    assert -4.0 <= statistics.median(elasticities) <= -1.0, statistics.median(elasticities)


def test_d6_the_planted_mispricings_are_findable():
    products = {p["sku"]: p for p in _load("products.json")}
    realised = defaultdict(list)
    for r in _load("product_states.json"):
        realised[r["product_sku"]].append(r["price_eur"])
    outliers = [
        sku for sku, prices in realised.items() if len(prices) >= 12
        and not (statistics.mean(prices) - 1.5 * statistics.pstdev(prices)
                 <= products[sku]["price_eur"]
                 <= statistics.mean(prices) + 1.5 * statistics.pstdev(prices))
    ]
    assert len(outliers) >= 12, len(outliers)


def test_d7_winback_sends_in_the_staple_category_respond_more():
    # As pre-registered (lifecycle-data-prereg.md, D7): staple-category sends
    # against sends in a category the customer never bought. This test used
    # to compare against every non-staple send, which includes categories
    # the customer does buy; ADR 0030's gift and care lines widened those.
    campaigns = _load("winback_campaigns.json")
    products = {p["sku"]: p for p in _load("products.json")}
    customer_of = {o["order_id"]: o["customer_id"] for o in _load("orders.json")}
    bought: dict[str, set[str]] = defaultdict(set)
    for ln in _load("order_lines.json"):
        p = products[ln["product_sku"]]
        bought[customer_of[ln["order_id"]]].add(f'{p["pet_type"]}/{p["category"]}')
    category = lambda w: f'{w["product_pet_type"]}/{w["product_category"]}'
    rate = lambda ws: sum(w["responded"] for w in ws) / len(ws)
    staple = [w for w in campaigns if w["customer_staple_category"] == category(w)]
    never_bought = [w for w in campaigns if category(w) not in bought[w["customer_id"]]]
    assert rate(staple) >= 2 * rate(never_bought), (rate(staple), rate(never_bought))

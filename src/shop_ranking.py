"""How the Shop ranks products for a shopper (ADR 0031): shared by the
grid, search and a product's alternatives.

1. `_recommend` on `impressions`, goal `purchased`, with the shopper's
   profile, the month and the cart as context (`shop_context`), the
   household rule as a filter on the candidates, and the cart's own items
   left out. Its `$why` gives each product's reasons (`shop_reasons`).
2. Anything the shopper bought in their last order is re-asked, in one
   `_batch`, as `_predict purchased` with `just_bought: true`: Aito has
   learned that a shopper rarely re-buys what they just bought (ADR 0030,
   check A8), so those fall, and the card shows by how much.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from functools import partial

from src.aito_client import AitoClient, AitoError
from src.lookup_errors import UnknownProductError
from src.shop_context import FOOD, basket_words, rule_filter, shopper_where, shopper_where_from_orders
from src.shop_history import orders_before
from src.shop_features import ProductFeature, product_features
from src.shop_offers import offers_of, states_this_month
from src.shop_personas import Shopper, shopper
from src.shop_reasons import CART, LAST_ORDER, PETS, Reason, has_own_lift, log_unknown_operators, reasons_for
from src.shop_rescore import ScoreAdjustment
from src.shop_why import shop_why
from src.timing import submit_in_request

logger = logging.getLogger("shop.ranking")

PRODUCT_FIELDS = ["sku", "name", "brand", "pet_type", "category", "price_eur", "avg_rating", "tags"]


@dataclass(frozen=True)
class ShopItem:
    sku: str
    name: str
    brand: str
    pet_type: str
    category: str
    price_eur: float
    p: float                        # P(purchased) for this shopper, now
    reasons: list[Reason]           # Aito's: what lifts this product for this shopper
    avg_rating: float | None        # facts, not reasons: the data can't say
    offer_pct: float | None         # how much they lift a purchase
    keeps_rule: bool                # food that keeps the household's rule
    p_if_new: float | None = None   # for a just-bought item: its P before the re-ask
    # The sandbox's re-scored Shop (ADR 0043, src/shop_rescore.py):
    measured_rank: int | None = None          # its rank by Aito's $p, before re-scoring
    adjustment: ScoreAdjustment | None = None  # set when its 2026-05 state re-scored it
    # Other SKUs of the same name this card stands for (`src/same_name.py`).
    same_name_skus: list[str] = field(default_factory=list)
    # The full `$why` chain behind `p`, for the card's ? popover (src/shop_why.py); `reasons`
    # above is its short form. None once `p` is re-asked (just bought): the chain is the old one.
    why_explanation: dict | None = None
    # The tokens behind "this one's features" (src/shop_features.py): the one term of the chain
    # `$why` can't break down.
    features: list[ProductFeature] = field(default_factory=list)


@dataclass(frozen=True)
class ShopScope:
    """Who is shopping, when, and with what in the cart."""
    shopper: Shopper
    month: str
    rule: str | None
    pets: str               # declared by the household: "dog cat"; else read from its orders
    pets_declared: bool
    cart: list[dict]
    context: dict           # the `where` as context: declared pets, month, cart
    orders: list[dict]      # the shopper's orders before `month`, oldest first
    # An experiment, how the last order enters the query: "" not at all; "cart" as cart words (measured to lose,
    # last-basket-prereg.md); "path" / "path2" by the chained-basket links (ADR 0047), one or two orders back.
    recent_basket: str = ""

    @property
    def last_order_skus(self) -> list[str]:
        return self.orders[-1]["skus"].split() if self.orders else []

    def where(self, *, only: list[str] | None = None, exclude: list[str] = ()) -> dict:
        """The `_recommend` where: context, the rule filter, and which candidates."""
        # Ranked as if not just bought; items from the last order are re-asked.
        where = {**self.context, "just_bought": False}
        if (keeps_rule := rule_filter(self.rule)) is not None:
            where.update(keeps_rule)
        left_out = [p["sku"] for p in self.cart] + list(exclude)
        if only is not None:
            where["product_sku"] = {"$or": [s for s in only if s not in left_out]}
        elif left_out:
            where["product_sku"] = {"$not": {"$or": left_out}}
        return where


LAST_ORDER_PATH = "context.last_order.basket_categories"
PREVIOUS_ORDER_PATH = "context.last_order.previous_order.basket_categories"
IDENTITY = "context.customer"    # the customer themselves: their own showings and what they did


def shop_scope(client: AitoClient, shopper_key: str, month: str, cart_skus: list[str],
               *, identity: bool = False, recent_basket: str = "", season: bool = True) -> ShopScope:
    """`identity`: also condition on the customer themselves (`context.customer`), beside their pets.
    Off by default: the sweeps found it ties on ranking and overconfides the probabilities (ADR 0033);
    it is an experiment.

    `season`: the month is evidence (`context.month`). Without it the month still decides which orders and
    offers count as "now"; it just isn't a condition. The shop-wide lift of a month ("Sells in April ×2.0")
    is the same for every product, so it can lift a cat product over a dog household's own (2026-10-26)."""
    s = shopper(shopper_key)
    # The reads below don't depend on each other, so each round is one round trip, not one per read
    # (a round trip to the shared instance is ~45 ms; a small query is a few).
    with ThreadPoolExecutor(max_workers=3) as pool:
        customer_job = submit_in_request(pool, partial(client.search, "customers",
                                                       where={"customer_id": s.customer_id}, limit=1))
        orders_job = submit_in_request(pool, orders_before, client, s.customer_id, month)
        cart_job = submit_in_request(pool, _cart, client, cart_skus)
        customer, orders, cart = customer_job.result()["hits"][0], orders_job.result(), cart_job.result()
    declared = customer.get("pets")
    with ThreadPoolExecutor(max_workers=2) as pool:
        # Pets read from the orders (most customers declare none, ADR 0045) and the last order as cart words
        # each need product rows.
        pets_job = None if declared else submit_in_request(pool, _pets_of_orders, client, orders)
        last_job = (submit_in_request(pool, _cart, client, sorted(set(orders[-1]["skus"].split())))
                    if recent_basket == "cart" and orders else None)
        if declared:
            pets, context = declared, shopper_where(declared, cart, month)
        else:
            # Provisional: P, the form that needs no identity and so also serves a shopper who declined
            # tracking; the no-profile sweep (actionable-states-prereg.md) hasn't concluded which form the
            # Shop keeps.
            pets = pets_job.result()
            if not pets:
                raise UnknownShopperProfileError(
                    f"{s.customer_id} declared no pets and has no order before {month}: the Shop has nothing to read")
            context = shopper_where_from_orders(pets, cart, month)
        last_products = last_job.result() if last_job else []
    if not season:
        context = {k: v for k, v in context.items() if k != "context.month"}
    if recent_basket and orders:
        context = {**context, **_last_order_context(orders, cart, last_products, recent_basket)}
    if identity:
        # An id condition uses only the rows that carry that id: it brings none of the customer's fields,
        # and an id with no rows is no evidence at all (core, 2026-10-25). The pets stay, as a path.
        context = {**context, IDENTITY: s.customer_id}
    return ShopScope(shopper=s, month=month, rule=customer.get("diet"), pets=pets, pets_declared=bool(declared),
                     cart=cart, context=context, orders=orders, recent_basket=recent_basket)


class UnknownShopperProfileError(LookupError):
    """A shopper with no declared pets and no earlier order."""


def _last_order_context(orders: list[dict], cart: list[dict], last_products: list[dict], mode: str) -> dict:
    """The last order as conditions: "cart" puts its words in the cart's field (a different claim from the
    one the cart's words learned); "path" and "path2" condition on the order the session links to,
    and the one before it, by path (ADR 0047), with the words stored on the orders."""
    if mode == "cart":
        words = basket_words(last_products + cart)
        return {"context.basket_categories": {"$and": [{"$match": w} for w in words]}}
    if mode not in ("path", "path2"):
        raise ValueError(f"Unknown way to use the last order: {mode!r}")
    last = orders[-1]
    if "basket_categories" not in last:
        raise AitoError("This database has no chained baskets (ADR 0047): run scripts/add_chained_baskets.py on its env")
    where = {LAST_ORDER_PATH: {"$and": [{"$match": w} for w in last["basket_categories"].split()]}}
    before = next((o for o in orders if o["order_id"] == last.get("previous_order")), None)
    if mode == "path2" and before is not None:
        where[PREVIOUS_ORDER_PATH] = {"$and": [{"$match": w} for w in before["basket_categories"].split()]}
    return where


def _pets_of_orders(client: AitoClient, orders: list[dict]) -> str:
    """The pet types of the products in `orders`, as `contexts.pets_from_orders` writes them."""
    skus = sorted({sku for o in orders for sku in o["skus"].split()})
    if not skus:
        return ""
    found = client.search("products", where={"sku": {"$or": skus}}, limit=len(skus))["hits"]
    if len(found) != len(skus):
        raise AitoError(f"Orders hold {len(skus)} products, the catalogue returned {len(found)}")
    return " ".join(sorted({p["pet_type"] for p in found}))


def ranked_items(client: AitoClient, scope: ShopScope, where: dict, limit: int) -> list[ShopItem]:
    """The `_recommend` for `where`, with reasons, facts and the just-bought re-ask, by P."""
    hits = client.recommend("impressions", where, "product_sku", {"purchased": True},
                            select=PRODUCT_FIELDS + ["$p", "$why"], limit=limit)["hits"]
    # The month's states and the re-ask of the last order's items in the hits are independent: one round trip.
    just_bought = [h["sku"] for h in hits if h["sku"] in set(scope.last_order_skus)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        reask = submit_in_request(pool, _p_if_just_bought, client, scope.context, just_bought) if just_bought else None
        states = states_this_month(client, [h["sku"] for h in hits], scope.month)
        p_now = reask.result() if reask else {}
    offers = offers_of(states)
    unreadable: list[str] = []
    unknown: set[str] = set()
    items = [_item(h, scope.context, states.get(h["sku"]), offers.get(h["sku"]), scope.rule is not None, scope.pets.split(),
                   LAST_ORDER if scope.recent_basket == "cart" and not scope.cart else CART, unreadable, unknown)
             for h in hits]
    log_unknown_operators(unknown)   # once per grid
    if unreadable:
        explainable = sum(1 for h in hits if has_own_lift(h["$why"], h["sku"]))
        detail = "; ".join(unreadable)[:2000]
        if len(unreadable) == explainable:
            # Every card that could have reasons lost them: the reader no longer matches the engine, and a
            # chip-less grid would look healthy (CPO review of #214).
            raise AitoError(f"Shop grid: every card's reasons were unreadable ({len(unreadable)} cards): {detail}")
        # One ERROR per grid.
        logger.error("Shop grid: %d/%d cards without reasons: %s", len(unreadable), explainable, detail)
    # A re-asked card shows the re-ask's P, so neither the popover nor the reasons of the first query's $why explain it any more:
    # never carry a $why across an override (td-20261218210613151145)
    items = [replace(i, p=p_now[i.sku], p_if_new=i.p, why_explanation=None, reasons=[]) if i.sku in p_now else i for i in items]
    return sorted(items, key=lambda i: -i.p)


def _cart(client: AitoClient, skus: list[str]) -> list[dict]:
    if not skus:
        return []
    if len(set(skus)) != len(skus):
        raise ValueError(f"The cart lists a product twice: {', '.join(skus)}")
    found = {p["sku"]: p for p in client.search("products", where={"sku": {"$or": skus}}, limit=len(skus))["hits"]}
    missing = [s for s in skus if s not in found]
    if missing:
        raise UnknownProductError(f"No product {', '.join(missing)} in the catalogue")
    return [found[s] for s in skus]


def _p_if_just_bought(client: AitoClient, context: dict, skus: list[str]) -> dict[str, float]:
    """P(purchased) of each of the last order's items if the shopper had just bought it (`just_bought: true`)."""
    answers = client.batch([
        {"from": "impressions", "where": {**context, "product_sku": sku, "just_bought": True}, "predict": "purchased"}
        for sku in skus
    ])
    return {sku: _p_true(answer, sku) for sku, answer in zip(skus, answers)}


def _p_true(answer: dict, sku: str) -> float:
    for hit in answer.get("hits", []):
        if hit.get("feature", hit.get("$value")) is True:
            return float(hit["$p"])
    raise AitoError(f"_predict purchased for {sku} had no `true` hit: {str(answer)[:200]}")


def _item(hit: dict, context: dict, state: dict | None, offer_pct: float | None, has_rule: bool, pets: list[str],
          cart_label: str = CART, unreadable: list[str] | None = None,
          unknown: set[str] | None = None) -> ShopItem:
    """`unreadable`: the caller's list of cards whose reasons could not be read (it logs them, once per grid);
    without it, such a card is logged here. `unknown`: the same for operators this app doesn't know."""
    rating = hit.get("avg_rating")
    try:
        reasons = reasons_for(hit["$why"], hit["sku"], cart_label, unknown)
    except AitoError as e:
        # One card's explanation must not fail the whole Shop: the card goes without chips, loudly logged.
        if unreadable is None:
            logger.error("Shop card %s shown without reasons: %s", hit["sku"], e)
        else:
            unreadable.append(f"{hit['sku']}: {e}")
        reasons = []
    if hit["pet_type"] not in pets:
        # Search shows other pets' products too (a gift). The declared pets can
        # still lift one, on a handful of impressions, but "fits your pets" it doesn't.
        reasons = [r for r in reasons if r.label != PETS]
    return ShopItem(
        sku=hit["sku"], name=hit["name"], brand=hit["brand"], pet_type=hit["pet_type"],
        category=hit["category"], price_eur=float(hit["price_eur"]), p=float(hit["$p"]),
        reasons=reasons,
        why_explanation=shop_why(hit["$why"], float(hit["$p"]), context),
        features=product_features(hit, state),
        avg_rating=None if rating is None else float(rating),
        offer_pct=offer_pct,
        # The rule filter lets through only food that keeps the rule.
        keeps_rule=has_rule and hit["category"] in FOOD and hit["pet_type"] in ("dog", "cat"),
    )

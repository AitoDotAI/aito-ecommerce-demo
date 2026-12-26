"""Why this product, for this shopper: reasons read from `_recommend`'s `$why`.

A `_recommend` hit's `$why` (no `basedOn`) holds, among its factors, the
lift of the product itself:

    {"type": "hitPropositionLift",
     "proposition": {"product_sku": {"$has": "SKU-PT-0553"}},
     "value": 7.97,
     "factors": [{"type": "relatedPropositionLift",
                  "proposition": {"context.month": "2026-04"}, "value": 1.32},
                 {"type": "relatedPropositionLift",
                  "proposition": {"$group": [{"$and": [{"context.basket_categories": …}]}]},
                  "value": 2.38}, …]}

The nested factors are how much each part of the `where` lifts *this*
product: the reasons behind the probability the card shows. The `where`
holds only what a shop observes (ADR 0033): the household's declared
pets, the month and the cart's category words. The cart can appear as
several factors (one per word); they multiply into one "your cart"
reason. (The nesting was probed 2026-10-17 on the shape before ADR 0033,
and seen again in the grid's `$why` on env `observable`, 2026-10-21.)

A product with too few impressions of its own has no such lift: its
`$why` holds only `hitLinkPropositionLift`, the prior from its features
(1 of the 60 top hits for a grain-free household, 2026-10-17). Aito has
nothing to break down, so the card shows no reasons.
"""

from __future__ import annotations

import calendar
import json
import logging
from dataclasses import dataclass

from src.aito_client import AitoError
from src.why_sentence import COMPARISONS, PREDICATES

logger = logging.getLogger(__name__)

PRESENT = {"$and", "$or", "$group", *PREDICATES}   # operators that say something is there
KNOWN = {*PRESENT, *COMPARISONS, "$not", "$on"}

# A reason smaller than this isn't worth a chip: ×1.1 is noise in a demo.
MIN_REASON_LIFT = 1.15

CART = "Goes with your cart"
BEFORE_LAST_ORDER = "Goes with the order before"
LAST_ORDER = "Goes with your last order"      # the cart words of the last order, when the cart is empty
PETS = "Fits your pets"
YOURS = "Your own history"                        # `context.customer`: the identity experiment
PETS_FROM_ORDERS = "Fits the pets you buy for"   # no declared profile: read from earlier orders (ADR 0045)


@dataclass(frozen=True)
class Reason:
    label: str    # "Goes with your cart", "Fits your pets", "Sells in April"
    lift: float   # how much it multiplies this product's odds of a purchase


def reasons_for(why: dict, sku: str, cart_label: str = CART, unknown: set[str] | None = None) -> list[Reason]:
    """The largest lifts behind `sku`'s probability, each at least MIN_REASON_LIFT.

    `unknown`: the caller's set of the operators this app doesn't know, which give no reason (it logs them,
    once per grid); without it, they are logged here."""
    log_here, unknown = unknown is None, set() if unknown is None else unknown
    own = [f for f in why["factors"]
           if f["type"] == "hitPropositionLift" and f["proposition"] == {"product_sku": {"$has": sku}}]
    if not own:
        return []
    if len(own) > 1:
        raise AitoError(f"$why for {sku} has {len(own)} lifts of the product itself, expected one: "
                        f"{json.dumps(why)[:300]}")
    lifts: dict[str, float] = {}
    for factor in own[0].get("factors", []):
        label = _label(factor["proposition"], unknown)
        if label == CART:
            label = cart_label
        if label is not None:
            lifts[label] = lifts.get(label, 1.0) * float(factor["value"])
    if log_here:
        log_unknown_operators(unknown)
    reasons = [Reason(label, round(lift, 2)) for label, lift in lifts.items() if lift >= MIN_REASON_LIFT]
    return sorted(reasons, key=lambda r: -r.lift)


def log_unknown_operators(unknown: set[str]) -> None:
    """One ERROR, if there are any: no reason is shown for them, but someone should teach this app what they mean."""
    if unknown:
        logger.error("Shop reasons: $why holds operators this app doesn't know, shown as no reason: %s", ", ".join(sorted(unknown)))


def _label(proposition: dict, unknown: set[str]) -> str | None:
    """A reason's label, or None for a part of the `where` that isn't a reason
    to show (`just_bought: false`: the grid asks every product that way), or
    for a `$group`: Aito's joint estimate of several conditions, which can rest
    on no rows at all; until `$why` reports support
    (td-20261020210945585150), a card shows only single-condition lifts. Nor is anything a reason
    but what is there: "no litter in the cart" is not "Goes with your cart" (`_is_a_plain_presence`).
    The ? popover says those conditions in full (src/why_sentence.py).
    Operators this app doesn't know are added to `unknown`."""
    if "$group" in proposition or not _is_a_plain_presence(proposition):
        unknown.update(_operators(proposition) - KNOWN)
        return None
    if _names_the_customers_own_fields(proposition):
        return None
    text = json.dumps(proposition)
    if "context.last_order.previous_order" in text:      # ADR 0047: the order before the last
        return BEFORE_LAST_ORDER
    if "context.last_order" in text:
        return LAST_ORDER
    if "context.basket" in text:
        return CART
    if "context.customer.pets" in text:   # the declared pets, as `$and` of `$match`
        return PETS
    if proposition.keys() == {"context.customer"}:
        return YOURS
    if "context.pets_from_orders" in text:
        return PETS_FROM_ORDERS
    if len(proposition) != 1:
        raise AitoError(f"Unexpected $why proposition: {text[:200]}")
    [(field, value)] = proposition.items()
    if isinstance(value, dict) and len(value) == 1:   # {"$has": "2026-04"}: the plain value in an operator
        [value] = value.values()
    if field == "just_bought":
        return None
    if field == "context.month" and isinstance(value, str):
        return f"Sells in {calendar.month_name[int(value[5:7])]}"
    raise AitoError(f"Unexpected $why proposition: {text[:200]}")


def _is_a_plain_presence(proposition: object) -> bool:
    """Whether every operator in `proposition` says that something is there: a value, a word, and `$and`
    or `$or` of those. `$not` says it is not there, `$on` is "A, given B", and one we don't know could be either."""
    if isinstance(proposition, list):
        return all(_is_a_plain_presence(p) for p in proposition)
    if not isinstance(proposition, dict):
        return True
    return all((not key.startswith("$") or key in PRESENT) and _is_a_plain_presence(value)
               for key, value in proposition.items())


def _operators(proposition: object) -> set[str]:
    """Every `$` key in `proposition`, at any depth."""
    if isinstance(proposition, list):
        return set().union(*map(_operators, proposition))
    if not isinstance(proposition, dict):
        return set()
    return {key for key in proposition if key.startswith("$")}.union(*map(_operators, proposition.values()))


def has_own_lift(why: dict, sku: str) -> bool:
    """Whether `sku`'s `$why` holds a lift of the product itself: only such a card can have reasons."""
    return any(f["type"] == "hitPropositionLift" and f["proposition"] == {"product_sku": {"$has": sku}}
               for f in why["factors"])


def _names_the_customers_own_fields(proposition: object) -> bool:
    """Whether any condition in `proposition` (through `$and`, `$or`, `$not`) is on the named customer's own fields.

    aito-core #2038 (v2.13.3): on a `_recommend`, a `context.customer: <id>` term can be rewritten into the
    customer row's own fields, so `$why` shows `context.customer.<field>` terms such as the customer's sex (seen
    2026-12-18; the exact proposition is in tests/test_shop_reasons.py). A person's
    attribute is never a reason on a card (ADR 0044), alone or inside a composite, and never folds into the cart
    or the month. The declared pets the query sends (`context.customer.pets` as `$match`es, a dict) stay a
    reason; the same field as a plain value is the decomposition and would count the pets twice."""
    if isinstance(proposition, list):
        return any(_names_the_customers_own_fields(p) for p in proposition)
    if not isinstance(proposition, dict):
        return False
    for field, value in proposition.items():
        if field.startswith("$"):
            if _names_the_customers_own_fields(value):
                return True
        elif field.startswith("context.customer."):
            if field != "context.customer.pets" or not isinstance(value, dict):
                return True
    return False

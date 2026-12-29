"""A business buyer's next order, drafted by Aito, on real data (ADR 0034).

One `_predict` per buyer, the exact query Aito core benchmarked on UCI
Online Retail II:

    {"from": "lines", "where": {"invoice.customer_id": id},
     "predict": "code", "limit": 24, "select": ["$p", "$value"]}

(the benchmark's body; the limit only says how much of the ranking to
return, and leaves room for the lines dropped below).

`lines` holds one row per (invoice, StockCode) before 2011-09-01, and
`invoice.customer_id` reaches through the `lines.invoice` link to the
invoice's buyer. So the ranking is P(code | a line of this buyer's): the
buyer's own history, plus what buyers like them ordered.

Lines that aren't products (postage, fees) are left out of the draft and of
the next order's size: `src/uci_not_goods.py`. `$p` is one product's share of
all order lines, under 1 % even at the top, so the page shows the rank and in
how many of the buyer's earlier orders the product was, not the number.

The draft is then set against what the buyer really ordered next (their
first invoice on or after the cutoff, which Aito never saw). The first
line's mark is the benchmark's hit@1 for this buyer, except where the
benchmark's own first suggestion was one of the lines left out here.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from src.aito_client import AitoClient, AitoError
from src.uci_not_goods import NOT_GOODS, NOT_GOODS_KINDS, is_goods
from src.uci_outcomes import BuyerOutcome, load_outcomes
from src.uci_products import lookup_products

DRAFT_LENGTH = 10
RANKED = DRAFT_LENGTH + len(NOT_GOODS)     # room to leave every line that isn't a product out
MAX_EARLIER_LINES = 5_000     # ten codes, one line each per earlier order


class UnknownBuyerError(LookupError):
    """The customer id has no invoice before the cutoff, so Aito has no history for them."""


@dataclass(frozen=True)
class DraftLine:
    code: str
    description: str
    earlier_orders: int       # how many of the buyer's earlier orders held it
    last_price_gbp: float
    ordered_next: bool        # in the buyer's next order (Aito never saw it)


@dataclass(frozen=True)
class DraftOrder:
    customer_id: str
    prior_invoices: int
    lines: list[DraftLine]
    draft_value_gbp: float    # the lines' last prices, one unit each
    next_order_date: str | None
    next_order_size: int      # distinct products in the next order; 0 if none
    left_out: list[str]       # the kinds of line that aren't products, for the page to say
    query: dict

    @property
    def top_suggestion_ordered(self) -> bool:
        """Was the first line in the next order? (The benchmark's hit@1, over products.)"""
        return bool(self.lines) and self.lines[0].ordered_next

    def to_dict(self) -> dict:
        return {**asdict(self), "top_suggestion_ordered": self.top_suggestion_ordered}


def draft_query(customer_id: str, limit: int = RANKED) -> dict:
    """The `_predict` body, exactly as sent, for the page's query panel."""
    return {"from": "lines", "where": {"invoice.customer_id": customer_id},
            "predict": "code", "limit": limit, "select": ["$p", "$value"]}


def predicted_codes(client: AitoClient, customer_id: str, limit: int = RANKED) -> list[tuple[str, float]]:
    """(code, $p) pairs, most probable first: Aito's answer as it is, postage and all.
    The benchmark counts on this ranking, so nothing is left out here."""
    body = draft_query(customer_id, limit)
    response = client.predict_rows(body["from"], body["predict"], where=body["where"],
                                   limit=body["limit"], select=body["select"])
    hits = response["hits"]
    if not hits:
        raise AitoError(f"_predict returned no codes for customer {customer_id}: {response}")
    # The value is in `$value` because the query selects it by that name.
    for hit in hits:
        if "$value" not in hit or "$p" not in hit:
            raise AitoError(f"_predict hit for customer {customer_id} lacks $value or $p: {hit}")
    return [(hit["$value"], float(hit["$p"])) for hit in hits]


def earlier_orders_with(client: AitoClient, customer_id: str, codes: list[str]) -> Counter[str]:
    """How many of the buyer's earlier orders held each code: `lines` has one row per (invoice, code)."""
    response = client.search("lines", where={"invoice.customer_id": customer_id, "code": {"$or": codes}},
                             select=["code"], limit=MAX_EARLIER_LINES)
    hits = response["hits"]
    if response["total"] > len(hits):
        raise AitoError(f"only {len(hits)} of {response['total']} earlier lines of customer {customer_id} could be read")
    return Counter(hit["code"] for hit in hits)


def draft_order(client: AitoClient, customer_id: str) -> DraftOrder:
    outcome = _outcome(customer_id)
    codes = [code for code, _ in predicted_codes(client, customer_id) if is_goods(code)][:DRAFT_LENGTH]
    products = lookup_products(client, codes)
    earlier = earlier_orders_with(client, customer_id, codes)
    ordered = {code for code in outcome.next_order.codes if is_goods(code)} if outcome.next_order else set()
    lines = [
        DraftLine(code=code, description=products[code].description, earlier_orders=earlier[code],
                  last_price_gbp=products[code].last_price_gbp, ordered_next=code in ordered)
        for code in codes
    ]
    return DraftOrder(
        customer_id=customer_id,
        prior_invoices=outcome.prior_invoices,
        lines=lines,
        draft_value_gbp=round(sum(line.last_price_gbp for line in lines), 2),
        next_order_date=outcome.next_order.date if outcome.next_order else None,
        next_order_size=len(ordered),
        left_out=NOT_GOODS_KINDS,
        query=draft_query(customer_id),
    )


def _outcome(customer_id: str) -> BuyerOutcome:
    outcome = load_outcomes().get(customer_id)
    if outcome is None:
        raise UnknownBuyerError(f"No customer {customer_id!r} with an order before 2011-09-01")
    return outcome

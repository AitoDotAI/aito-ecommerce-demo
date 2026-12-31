"""The StockCodes in UCI Online Retail II that aren't products.

The invoices book postage, fees and corrections as lines with a StockCode of
their own, so a prediction over `lines.code` can suggest them. A shop owner
can't sell "postage", so the page leaves these out and says so. A fixed list,
read off the data (every code on a customer's line that doesn't start with
five digits), never a guess by pattern: `PADS` (cushion pads) and `SP1002`
(a chalkboard) look the same and are products.

Aito's training data and query are unchanged: only what is shown is.
"""

from __future__ import annotations

NOT_GOODS: dict[str, str] = {
    "POST": "postage",
    "DOT": "postage",
    "C2": "carriage",
    "M": "manual entries",
    "D": "discounts",
    "ADJUST": "corrections",
    "ADJUST2": "corrections",
    "BANK CHARGES": "bank charges",
    "AMAZONFEE": "marketplace fees",
    "CRUK": "charity commission",
    "B": "bad debt",
    "S": "samples",
    "TEST001": "test products",
    "TEST002": "test products",
}

# What the page says it left out, each kind once, in the list's order.
NOT_GOODS_KINDS: list[str] = list(dict.fromkeys(NOT_GOODS.values()))


def is_goods(code: str) -> bool:
    return code not in NOT_GOODS

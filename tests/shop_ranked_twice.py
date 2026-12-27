"""The Shop's search with every match ranked first, however few they are.

`src/shop_search.py` skips that first ranking when it would choose nothing.
Its result must stay the one below: `tests/test_shop_search.py` compares
them on a fake Aito, `scripts/probe_shop_search_once.py` on a real one.
One difference from how the search was before: when the rule leaves out
every match, it asked once more with no candidates; here it stops.
"""

from __future__ import annotations

from src.same_name import one_per_name
from src.shop_ranking import ShopItem, ranked_items, shop_scope
from src.shop_search import RANKED, RESULTS


def ranked_twice(client, shopper: str, month: str, text_lift: dict[str, float], **scope_options) -> list[ShopItem]:
    """`text_lift`: {sku: how well its name matches}, for the products the words name."""
    scope = shop_scope(client, shopper, month, [], **scope_options)
    hits = client.recommend("impressions", scope.where(only=list(text_lift)), "product_sku", {"purchased": True},
                            select=["sku", "$p"], limit=len(text_lift))["hits"]
    top = sorted(hits, key=lambda h: -h["$p"] * text_lift[h["sku"]])[:RANKED]
    if not top:
        return []
    items = ranked_items(client, scope, scope.where(only=[h["sku"] for h in top]), RANKED)
    return one_per_name(sorted(items, key=lambda i: -i.p * text_lift[i.sku]))[:RESULTS]

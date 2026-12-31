"""Probe: does a real Aito give a Shop search the same results whether the matches are ranked once or twice?

`src/shop_search.py` skips its first `_recommend` when the words name no more than RANKED products. The fake Aito of
`tests/test_shop_search.py` can't say whether the engine's `$p` stays the same when the candidates are the same set. This loads
a sample of the release (the free image caps a table at about 10,000 rows) into a LOOPBACK engine and compares, for each shopper,
word and set of conditions, the app's own `search_shop` with `tests/shop_ranked_twice.py`: same products, same order, same card.
It also checks that asking for a word's singular and plural (`with_other_forms`) only adds products: the ones that the typed
word names keep their text lift, and "treat" finds what "treats" finds.
Run: AITO_PROBE_URL=http://127.0.0.1:<port> uv run python -m scripts.probe_shop_search_once   (refuses a non-loopback URL)
"""

from __future__ import annotations

import os
import re
import sys
from collections import Counter
from dataclasses import replace
from urllib.parse import urlparse

from src.aito_client import AitoClient
from src.config import Config
from src.data_loader import create_schema, delete_table, load_fixture, optimize_table, upload_data
from src.schema import SCHEMAS
from src.shop_context import FOOD, RULE_WORDS
from src.shop_personas import SHOPPERS
from src.shop_search import RANKED, _name_matches, search_shop, with_other_forms
from tests.shop_ranked_twice import ranked_twice

BASE = os.environ.get("AITO_PROBE_URL", "")
MONTH = "2026-04"
MAX_IMPRESSIONS = 9000     # under the free image's cap
WORDS = 16
# Words that name food both within and against the grain-free rule ("breed": only against it). There the two ways send different
# candidates: ranked twice, the last query lists only the products the rule let through; ranked once, it lists them all.
RULE_WORDS_TO_TRY = ["duck", "sheba", "control", "weight", "whitefish", "value", "breed"]
# As the page asks by default (the household's pets, no customer, no season), with the customer, and with the season.
CONDITIONS = {"page default": {"identity": False, "season": False}, "with customer": {"identity": True, "season": False}, "with season": {"identity": False, "season": True}}
SAME_P = 1e-9


def sample() -> dict[str, list[dict]]:
    """The shoppers' own history and other customers' until the cap, with every row they link to."""
    all_contexts = {c["context_id"]: c for c in load_fixture("contexts")}
    shoppers = {s.customer_id for s in SHOPPERS}
    impressions = sorted(load_fixture("impressions"), key=lambda i: all_contexts[i["context"]].get("customer") not in shoppers)
    impressions = impressions[:MAX_IMPRESSIONS]
    contexts = [all_contexts[c] for c in dict.fromkeys(i["context"] for i in impressions)]
    customers = {c["customer"] for c in contexts if c.get("customer")} | shoppers
    states = {i["product_state"] for i in impressions}
    return {
        "products": load_fixture("products"),
        "customers": [c for c in load_fixture("customers") if c["customer_id"] in customers],
        "product_states": [s for s in load_fixture("product_states") if s["product_state_id"] in states or s["month"] == MONTH],
        "orders": [o for o in load_fixture("orders") if o["customer_id"] in customers],
        "contexts": contexts,
        "impressions": impressions,
    }


def words_naming_few(products: list[dict]) -> list[str]:
    """Words that name 1 to RANKED products, spread over that range."""
    holding = {}
    for p in products:
        for w in set(re.findall(r"[a-z]{3,}", p["name"].lower())):
            holding.setdefault(w, set()).add(p["sku"])
    named = {w: len(set().union(*(holding.get(f, set()) for f in with_other_forms(w).split()))) for w in holding}
    few = sorted((n, w) for w, n in named.items() if n <= RANKED)
    return [few[round(i * (len(few) - 1) / (WORDS - 1))][1] for i in range(WORDS)]


def against_the_rule(products: list[dict], rule: str | None) -> set[str]:
    """The SKUs a household with this diet rule is never offered, as `shop_context.rule_filter` says it."""
    if rule is None:
        return set()
    return {p["sku"] for p in products if p["category"] in FOOD and p["pet_type"] in ("dog", "cat")
            and RULE_WORDS[rule].lower() not in re.findall(r"\w+", p["name"].lower())}


def difference(once: list, twice: list) -> str | None:
    if [i.sku for i in once] != [i.sku for i in twice]:
        return f"order: once {[i.sku for i in once]}, twice {[i.sku for i in twice]}"
    for a, b in zip(once, twice):
        if abs(a.p - b.p) > SAME_P:
            return f"{a.sku}: P once {a.p}, twice {b.p}"
        if (a.p_if_new is None) != (b.p_if_new is None) or abs((a.p_if_new or 0) - (b.p_if_new or 0)) > SAME_P:
            return f"{a.sku}: P before the re-ask once {a.p_if_new}, twice {b.p_if_new}"
        # The explanation is left out: it is P's own chain of numbers, which may differ in the last digit as P may.
        if replace(a, p=0, p_if_new=None, why_explanation=None) != replace(b, p=0, p_if_new=None, why_explanation=None):
            return f"{a.sku}: the card differs: once {a}, twice {b}"
    return None


def other_forms_failures(client: AitoClient) -> list[str]:
    """Typed against asked, on the engine: nothing lost, no lift changed, and either form finds the other's products."""
    failures = []
    for one, many in (("treat", "treats"), ("dog", "dogs"), ("stick", "sticks"), ("pellet", "pellets")):
        found = {}
        for word in (one, many):
            typed, asked = _name_matches(client, word), _name_matches(client, with_other_forms(word))
            found[word] = set(asked)
            print(f"forms: '{word}' names {len(typed)} products as typed, {len(asked)} with its other form")
            lost = set(typed) - set(asked)
            changed = [sku for sku in set(typed) & set(asked) if abs(asked[sku] / typed[sku] - 1) > SAME_P]
            if lost or changed:
                failures.append(f"forms of '{word}': {len(lost)} products lost, {len(changed)} text lifts changed")
        if not found[one] or found[one] != found[many]:
            failures.append(f"'{one}' and '{many}' find different products: {len(found[one])} and {len(found[many])}")
    return failures


def main() -> None:
    if urlparse(BASE).hostname not in ("127.0.0.1", "localhost", "::1"):
        sys.exit(f"refusing a non-loopback engine URL: {BASE!r}")
    client = AitoClient(Config(aito_api_url=BASE, aito_api_key="local", public_demo=False))
    print("engine", os.environ.get("ENGINE_IMAGE", "(not given)"), client.engine_version())
    rows = sample()
    for table in reversed(rows):
        delete_table(client, table)
    for table, records in rows.items():
        create_schema(client, table, SCHEMAS[table])
        upload_data(client, table, records)
        optimize_table(client, table)

    compared: Counter = Counter()
    ruled = 0
    failures = other_forms_failures(client)
    rules = {c["customer_id"]: c.get("diet") for c in rows["customers"]}
    for word in words_naming_few(rows["products"]) + RULE_WORDS_TO_TRY:
        lift = _name_matches(client, with_other_forms(word))
        if not 0 < len(lift) <= RANKED:
            sys.exit(f"'{word}' names {len(lift)} products: not a word that is ranked once")
        for shopper in SHOPPERS:
            left_out = against_the_rule(rows["products"], rules[shopper.customer_id]) & set(lift)
            for name, conditions in CONDITIONS.items():
                search = f"'{word}' ({len(lift)} products, {len(left_out)} against the rule), {shopper.key}, {name}"
                once = search_shop(client, shopper.key, MONTH, [], word, **conditions).items
                differs = difference(once, ranked_twice(client, shopper.key, MONTH, lift, **conditions))
                compared[name, "more than one result" if len(once) > 1 else "one result" if once else "no result"] += 1
                if differs:
                    failures.append(f"{search}: {differs}")
                if left_out & {i.sku for i in once}:
                    failures.append(f"{search}: shows a product against the rule")
                if left_out and len(once) > 1:
                    ruled += 1
                    print(f"with the rule: {search}: {len(once)} shown")
    for (name, kind), n in sorted(compared.items()):
        print(f"{name}, {kind}: {n} searches")
    print("\n".join(failures[:20]))
    if failures:
        sys.exit(f"{len(failures)} failures in {sum(compared.values())} searches")
    if not any(kind == "more than one result" for _, kind in compared):
        sys.exit("No search had two results: nothing was said about their order")
    if not ruled:
        sys.exit("No search showed several products and left some out by the rule: nothing was said about the rule")
    print(f"all {sum(compared.values())} searches: the same results in the same order, once or twice; "
          f"in {ruled} of them the rule left products out and several were shown")


if __name__ == "__main__":
    main()

# Verification: "A, given B" and other conditions said as a sentence

A factor of an explanation can hold `$on` ("A, given B"), `$not` over several conditions, or an operator
this app does not know. This pass looks at the three places that print a factor.

**How it was run (2026-12-26).** `./do verify` isn't wired to an adversary agent yet, so the author of the
change ran this by hand. The real components (`WhyPopover`, `ProductCard`, `KpiPanel`) were bundled into a
local page and opened in headless Chrome. The factors are made up, and they went through the app's own
readers (`process_why`, `shop_why`, `reasons_for`, `kpi_estimate`). No request was sent to Aito, and the
whole app was not run.

| Place | What was tried | Result |
|---|---|---|
| Popover, 520 px wide | One word held, several words held, a range under `$not`, an unknown operator, an ordinary highlight, an ordinary "is not" | Pass: each has its text and its lift; the highlight and "is not" look as before ([picture](why-given/popover.png)) |
| Shop card, 360 px | `$on` over the cart, "no litter in the cart", a month, the pets | Pass: "Goes with your cart" does not appear; "Sells in April" does (the card shows only the strongest reason) ([picture](why-given/shop-card.png)) |
| Shop card's popover, 1100 px | A group that holds a word and a sentence; the parts of the product's own lift | Pass: the sentence is not hidden by marked words, and every part has a text ([picture](why-given/shop-card-why.png)) |
| KPI panel, 560 px | Two factors that are sentences, a value inside `$not`, a number, an unknown operator, a group of both kinds | Pass: "10-15" keeps its hyphen in a sentence, and nothing crashes ([picture](why-given/kpi-panel.png)) |

The browser's console held no error in any of the four.

## Found by review and by this pass, and fixed

- "No litter in the cart" gave the reason "Goes with your cart", and an absent pet gave "Fits your pets".
- `{"context.month": {"$not": …}}` raised a `KeyError` and failed the whole grid.
- A value inside `$not` reached the KPI panel as an object, and the panel crashed.
- On the Shop card, marked words hid a sentence in the same group.

## Known limits (not failures)

- `{"tenure_months": {"$gte": 6}}` on its own still reads "is 6". Older than this change.
- A sentence uses the field's path ("product_state.stock is not low"), not its label on the page.

## Later the same day: very small lifts

A lift under 0.05 was printed as "0.0×", so the line of factors was false on its face, and one under
0.0005 (or exactly 0) raised a `ValueError` on the Shop. Checked in the same way, with a lift of 0.0052:
[the popover](why-given/small-lift-popover.png) and [the KPI panel](why-given/small-lift-kpi-panel.png).
Lifts of 0.0004 and 0 are covered by tests.

# Pre-registration: misplaced promotions (planted effect M1)

Written 2026-11-27, **before** the generator was changed for M1 and before
any generation with it. Every metric, seed and threshold below is fixed now.
The generator is not re-tuned against these checks after seeing them; if it
has to change, this file is amended first, dated, with the reason.

**Why.** Antti 2026-11-27: the pet store should be actionable, "there are
cases were you want discounts and we're the discounts are misplaced". Until
now every promotion lifts demand (P6 shopper odds, the ranker's offer
placement, the offer landing page), so a margin view of the generated shop can
only ever list noise as "sold no more on discount". The mispriced SKUs
(ADR 0027, list price too high) stay the case where a lower price is wanted.

(`D1`–`D3` are already ADR 0062's demand-dynamics switches, so this effect is
`M1`.)

## The planted effect

- **M1, misplaced promotions** (`planted_switches.ON["M1"]`, on in the
  committed fixtures once merged): 15 SKUs (`N_MISPLACED`) are drawn from the
  SKUs that `plan_promotions` puts on offer in at least 3 months of the window
  (`MISPLACED_MIN_MONTHS`) and that are not mispriced, sorted by SKU, sampled
  with their own RNG `stream(seed, "M1")`. The promotion calendar, the
  elasticities and every other draw are unchanged.
- For these SKUs the discount is **still given** (the price paid is the
  discounted one, so the margin is lost), but it moves **nothing**: a
  shopper's odds (P6, click and purchase), the ranker's offer placement and
  the offer landing page see the product as if it were at full price. A real
  shop has such promotions: a price cut its buyers don't respond to, on a
  product the promotion doesn't reach.
- The answer key gains `data/answer_key/misplaced_promotions.json` (the SKUs);
  Aito never sees it.

## Checks

Seeds **42, 7, 99** and the fresh **5113, 6007, 8191** (never used by this
repo's checks). *Pooled* means over all six seeds together.

**M1-0, the switch is the only change (absolute).** With `ON["M1"] = False`,
the generator on this branch writes the same bytes as `origin/main` at
a9361ab for every file it writes (all 24, including the git-ignored
`impressions.json`, `contexts.json`, `experiment_showings.json`), on seeds 42
and 7.

The next checks read the planted generation's `monthly_sales` and
`product_states`, over the **last 8 months** of each seed, and compute a
product-month's **share ratio** exactly as the Shopify app's Margin watch does
(aito-shopify `computeMargin`, `margin-page.js`): its share of the shop's units
that month over its pooled share in its full-price months among the 12 before;
**comparable** when it has a full-price month there and at least 10 units
(`MIN_CELL`) both in the month and in its baseline. *Controls* are the month's
comparable full-price product-months.

| id | what | pass |
|---|---|---|
| M1-a | geometric mean share ratio of the misplaced SKUs' comparable offer product-months ÷ that of the controls, pooled | within [0.9, 1.1] |
| M1-b | the same for every other comparable offer product-month (the working promotions) ÷ controls, pooled | ≥ 1.2 |

**Margin watch on the new data.** The certainty rule of aito-shopify PR #396
as it stands at f0306a7 (each offer product-month judged against that month's
full-price controls by rank; `certaintyNull` / `certaintyOf` in
`margin-watch.js`), run by `scripts/check-certainty-null.mjs` with the answer
key splitting misplaced from working. Rates are of judged offer
product-months, pooled. #396's own bar form is still Antti's decision; these
bars are about this data, not about #396.

| id | what | pass |
|---|---|---|
| MW-1 | misplaced: "Sure (higher)" | ≤ 5 % |
| MW-2 | misplaced: "Sure or Likely (higher)" (nominal 10 %, one-sided) | ≤ 15 % |
| MW-3 | working minus misplaced, "Sure or Likely (higher)" | ≥ 5 percentage points |

A failed check is reported as failed, with its numbers; nothing is moved.

## Who else is affected

aito-core's benches pin this repo at ce14ff2 and 45067d5 and are unaffected.
Once merged, every fresh generation from this repo carries M1. Regenerating
the Cartman demo data and loading it into the shared env are Antti's steps.

## Amendment 1, 2026-11-27 20:59Z (before any check was computed)

Seed 5113 cannot be generated at all: on `origin/main` a9361ab, with M1
absent, `generate_fixtures` stops in the incident planner
(`AssertionError: incident line dog/dry-food/None/('Salmon',) has 2 SKUs, need 3`;
ADR 0056's incidents need anchor lines a seed's catalogue may lack). A fresh
seed that does not generate on main is replaced by the **smallest seed above
it that generates on main**, found by generating on main only, with no check
read. Nothing else changes. M1-0 had already been run (seeds 42 and 7: all 24
files byte-identical to main).

## Amendment 2, 2026-11-30 (Antti 30.11; before any code or generation for it)

Antti, 30.11, on the M1-a failure: pricing findings should be ranked by
confidence and impact, so low volume sinks on its own; and low volume may
itself be the finding ("caused by mispricing or ... items we want removed"),
which "speaks a bit against systematically cutting out all low volume items".
So M1 keeps its draw from all promoted SKUs (no volume filter), and two more
planted effects give the shop its low-volume cases. M1's run of 27.11 stands
as reported (M1-a failed); nothing below rescores it.

A finding made while reading the code: the 15 mispriced SKUs (ADR 0027) have
their list price raised before history starts, so `raised_since` is 1.0 and
nothing lowers their demand; they are price outliers of their category only.
They stay as they are.

### M2, overpriced low sellers (`ON["M2"]`)

10 SKUs (`N_OVERPRICED`), drawn with `stream(seed, "M2")` from the SKUs sorted
by SKU that are not mispriced, not M1, not `DEMO_ANCHORS` and not launched in
the window. Their list price is raised in place by a markup drawn per SKU from
(1.35, 1.55) (`OVERPRICED_MARKUP`), after `plan_promotions` and before the
catalogue events. Unlike the mispriced, the markup weighs on demand: cart and
purchase odds × markup^ε, click × markup^(ε/3) (ε the SKU's own elasticity,
as L2 does for a list-price rise). Offers work on them as on any product.

### M3, dead products (`ON["M3"]`)

10 SKUs (`N_DEAD`), drawn with `stream(seed, "M3")` from the same pool minus
M2's. Nobody wants them at any price: click, cart and purchase odds × 0.15
(`DEAD_ODDS`) in every month, on offer or not.

### Checks

Seeds 42, 7, 99 and the **three smallest seeds ≥ 9001 that generate on main
a9361ab** (found by generating on main only, no check read). Pooled over the
six. Units are `monthly_sales.units_sold` over the whole window.

| id | what | pass |
|---|---|---|
| M23-0 | M2 and M3 off (M1 on): byte-identical to this branch at f692422 with M1 on, seeds 42 and 7; all of M1, M2, M3 off: byte-identical to main a9361ab, seed 42 | identical |
| M2-a | Σ units of the M2 SKUs, planted ÷ the M2-off generation (same seed) | ≤ 0.80 |
| M2-b | every M2 SKU's list price ÷ its category's median list price (planted, first month) | ≥ 1.30 for all |
| M3-a | Σ units of the M3 SKUs, planted ÷ the M3-off generation | ≤ 0.25 |
| M3-b | Σ units of the M3 SKUs in their offer months ÷ the same months in the M3-off generation | ≤ 0.25 |
| M1-c | #206 re-check with no volume floor: the misplaced SKUs' pooled share ratio on offer (Σ units ÷ Σ shop units in their offer months, over Σ baseline units ÷ Σ baseline shop units, baseline as Margin watch: full-price months among the 12 before) ÷ the same pooled ratio of all full-price product-months with a baseline, last 8 months | within [0.9, 1.1] |

M1-c uses the six seeds above with M1, M2 and M3 all on. A failed check is
reported as failed; nothing is moved. The ranking that would put these on the
shop's pages (impact × confidence, a low-volume finding) is designed in
aito-shopify, not here, and is Antti's to pick.

### Amendment 2a, 2026-11-30 (before any generation for amendment 2)

M2's markup is applied right after `plan_catalogue_events` (which needs the
launches to exclude them), to `original_list` and `price_eur`. The events draw
nothing from prices, so this is the same list price from the start as "before
the catalogue events": `raised_since` stays 1.0 and a later rise compounds on
the marked-up price. The answer key gains `answer_key/low_sellers.json`.

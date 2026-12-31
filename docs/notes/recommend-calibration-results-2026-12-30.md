# Calibration of the Shop's figures on held-out impressions: results (30.12.2026)

Rule: `recommend-calibration-rule-2026-12-30.md`, committed before the run. Local engine v2.14.3 (873ba6a789), generated seed-42 data, February, March and April each held out in turn (the engine trained only on what is before the month). The two scripts that produced it are not in the repository yet.

## Headline

- **With the customer's identity in the query (config I: pets, month and identity, without the last order; the old default, identity with the last order and without the month, was not measured), `_recommend` is bad and `_predict` of the same conditions is good.** Over 2,744 held-out list impressions: (a) `_recommend` Brier 0.215, AUC 0.546; (b) `_predict` Brier 0.140, AUC 0.662; (c) the product's overall rate Brier 0.152, AUC 0.632. 279 impressions got a figure of 60 % or more (mean 92.9 %); 15.4 % of them were bought (95 % interval 11.6-20.1 %). By the rule's reading: the `_recommend` fault, not the conditions or the data (engine tickets td-20261014203906606327 and td-20261025121311386579).
- **Pets and month only (config P):** `_recommend` and `_predict` agree (Brier 0.141 and 0.140, AUC 0.656 and 0.665), and both beat the product's rate.
- **Pets, month and the last order as basket words (config L):** `_recommend` Brier 0.156, AUC 0.620; `_predict` 0.140 / 0.662. L is **no better than the product's own purchase rate** (0.152 / 0.632); it is clearly better than identity (0.215 / 0.546), and that is the reason for the change. The page's new default (pets and the last order, **without** the month: `season=0`) was not measured as such; L is the nearest, and the old default (identity plus last order) was not measured either.
- **Within one customer's grid** (256 customer-months): AUC 0.628 for `_recommend` without identity, 0.617 for `_predict` per product with identity, 0.571 for today's `_recommend` with identity. Ranking by `_predict` per product costs about five times a `_recommend` (one `_batch` of ~260 predictions took 1.8-2.4 s against 0.34-0.53 s locally) and gains nothing over dropping the identity.
- **Strictly by the rule (every reported bin inside its interval), nothing is calibrated:** the 0-20 % bin shows 9-10 % against 13-15 % observed in both (a) and (b), about four points low. The observed rate per month (18.4, 18.8, 16.1 %) is above the mean `_predict` figure (13.7-13.8 %) every month; a trend does not explain it (all-customer list purchase rate 8.3, 8.8, 10.5 %). An untested guess: the training mixes anonymous visitors, who buy less, with customers.
- **Sample shortfall:** the rule asks for at least 1,000 impressions per surface; the run reached 935 (for_you), 959 (search) and 850 (other lists) per configuration, after 733 impressions the page's own pets filter gives no figure for and 431 of customers the Shop cannot read were left out. The size of the gap does not depend on it.
- **Who the skipped rows are.** The 733 "no figure" impressions are of products outside the household's pets (the page filters them out); 1 of 733 was bought. The 431 "no profile" impressions (47 customers, no declared pets and no earlier order) were bought 16.7 % of the time, against 17.8 % for the scored rows. The result holds for the part the page shows.
- **Where the high figures are.** Of the 279 with 60 % or more, 248 are for a product this customer had never been shown before the month (an empty customer x product cell; mean figure 95.0 %, bought 15.3 %); the customers have 10-99 earlier impressions (median 18), so it is not the case of a customer with few rows. `_recommend`'s AUC with identity is worst at 30-99 earlier impressions (0.506) and at 100 or more (0.429). The cause is the engine's to find.
- **Side column:** in config I, impressions with 4-6 conditions: `_recommend` Brier 0.327, AUC 0.384 (worse than chance); with 1-3: 0.206 / 0.557. In config L, 977 of 2,744 impressions have a basket word that repeats a pets word; Brier is 0.157 / 0.157 / 0.150 for 1-3 / 4-6 / 7+ conditions.

## What this changed

"Picked for you" asks with the household's pets and the last order, without the month, and the Shop's search asks with the household's pets only, without the month and without the last order (`/api/shop/search` has no `recent`); neither asks with the customer's identity, for now. What the page asks was not measured exactly (see the deviation note). The identity choices stay in the page's settings.

## Deviation note, 31.12.2026

The rule file defines its P as pets, month and the last order's basket words, and its I as P plus the customer's identity, so the rule's I includes the last order. This file's tables call the rule's P config L and use P for pets and month only, and the table's I is pets, month and identity **without** the last order: it is not the rule's I. The rule is not rewritten. Two settings were not measured: the page's exact default (pets and the last order, no month) and the old default (identity and the last order, no month). A next step: measure exactly what the page asks, with and without the last order.

## Tables

All surfaces pooled, (a) `_recommend` / (b) `_predict` / (c) product rate:

| Config | (a) Brier, AUC | (b) Brier, AUC | (c) Brier, AUC |
|---|---|---|---|
| P: pets + month | 0.141, 0.656 | 0.140, 0.665 | 0.152, 0.632 |
| I: pets + month + identity (no last order; not the old default) | 0.215, 0.546 | 0.140, 0.662 | 0.152, 0.632 |
| L: pets + month + last order as basket words | 0.156, 0.620 | 0.140, 0.662 | 0.152, 0.632 |

Config I, the figure against what happened, by bin (all surfaces):

| Figure | (a) `_recommend` impressions | observed | (b) `_predict` impressions | observed |
|---|---|---|---|---|
| 0-20 % | 1,939 (mean 8.9 %) | 16.2 % | 2,070 (mean 10.1 %) | 14.0 % |
| 20-40 % | 450 (mean 26.4 %) | 25.1 % | 607 (mean 26.4 %) | 27.7 % |
| 40-60 % | 76 (not reported, under 100) | | 62 (not reported) | |
| 60-100 % | 279 (mean 92.9 %) | 15.4 % | 5 (not reported) | |

# Do the Shop's "N % buy it when shown" figures calibrate? The rule, written before the run

30.12.2026. Written and committed before any result of this check exists. The CPO's request: td-20261014203906606327 (`_recommend` with a text condition gives too-high `$p`).

## Unit and sample

- **Unit:** one held-out *impression*: a row of `impressions` with `placement = list` (not `buy_again`, not `checkout`) of an identified customer. The outcome is that impression's own `purchased`. The figure is the Shop's question for that customer, that month and an empty cart (the page does not know the session's cart), for that product.
- **Held out in turn:** 2026-04, then 2026-03, then 2026-02. For each month the local engine (v2.14.3, 873ba6a789, loopback) holds only impressions and contexts from *before* that month: later months are deleted from it before the run. Orders are read as the Shop reads them (before the month).
- **Surfaces:** the session's `surface`: `for_you` (the grid), `search`, and `other lists` (`category` + `bought_together`). A surface counts when it has at least 1,000 held-out impressions over the three months. Anonymous `landing` sessions are left out: the Shop has no household to condition on.
- **Sampling:** customer-months are drawn at random (fixed seed) until each surface reaches at least 1,000 impressions or the month runs out.
- A customer the Shop cannot read (no declared pets and no earlier order) is left out and counted. An impression the page's own query gives no figure for (for example the household's pets filter removes the product) is left out and counted; all three methods are scored on the same remaining impressions.

## The three ways, on the same impressions

- **(a) `_recommend` as the page asks:** `scope.where(only=[the customer-month's impressed products])` and `recommend: product_sku`, `goal: purchased`, `$p` of the product.
- **(b) `_predict` of `purchased`** with the product as a known condition, the same `where` plus `product_sku`.
- **(c) the product's overall rate**: purchased / shown over the training impressions (`list` placement) before the month. A product with no training impressions gets the training rate of all products, and is counted.
- Two page configurations, each scored: **P** (pets, month and last order's basket words; no identity) and **I** (the same plus the customer's identity: the grid's default).

## Measures and rule

- **Brier** (lower is better), **AUC**, and **bins** of the figure: 0-20, 20-40, 40-60, 60-100 %. A bin is reported only from **100 rows**. For each reported bin the observed rate has a Wilson 95 % interval; the bin is **calibrated** when its mean figure lies inside that interval.
- **(a) is good** when its Brier is below (c)'s, its AUC is at least 0.02 above (c)'s, and every reported bin is calibrated. Otherwise it is **bad**. The same test for (b).
- Reading, as the CPO set it: (b) good and (a) bad = the `_recommend` fault; both bad = the conditions or the data; both good = no fault here.
- **Side column:** the number of conditions in the query (pets words + basket words + month + identity) and how many of its basket words repeat a pets word; Brier and bins of (a) by that count (1-3, 4-6, 7 or more).
- If (a) is bad: ten rows with request and answer go to aito-azure-25, and the table to the CTO and the CPO. Nothing changes on screen meanwhile.

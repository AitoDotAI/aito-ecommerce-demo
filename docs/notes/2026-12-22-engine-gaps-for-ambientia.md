# Engine gaps (E1–E8), ranked by Ambientia value (22.12.2026, shopify-a)

- **For:** the CPO's assignment of the e-commerce core lanes (Antti 22.12: core R&D at full steam until Sunday).
- **Sources:**
  - the E items: `docs/notes/2026-11-18-analytics-from-aito-audit.md`, where each already has a board ticket, role aito-core;
  - Ambientia value: the completeness checklist (`ai/org/ambientia-completeness-checklist-2026-12-22.md`) and the decision-per-screen proposals (`docs/notes/decision-per-screen-proposals.md`).

**Columns:**
- **Changes answers?** "No (adds output)" means the existing value stays and something appears beside it (an interval, a median, a count), or a new query becomes possible. "**Yes, Antti's**" means a number a page shows today would change.
- **Size** is a guess for one core lane, before anyone reads the code paths: **S** days, **M** about a week, **L** two weeks or more.

## Ranked

| Rank | Item | Engine change, in one line | Unblocks for Ambientia | Size | Changes answers? |
|---|---|---|---|---|---|
| 1 | **E1** (td-20261117223415378201) | A 95 % interval, and optionally a p-value, on every `_relate` hit's lift, with an option for clustering by an id (customer) and a multiple-test correction | Every lift on Patterns, Reviews, Acquisition, Baskets and Search words, and the Patterns decision card ("3.2× more often than chance" with its interval). Today the app computes these intervals in Python (`src/lift_rows.py`, `src/design_effect.py`). The whitepaper could then say "Aito returns the uncertainty with the answer". | L | No (adds output). The lift is unchanged; the app's own intervals become the engine's. |
| 2 | **E2** (td-20261117223415593424) | A Wilson (or exact) interval on a count/proportion in a query answer (`_search`/SQL `count`) | The Acquisition card and table (conversion and "customers who stay", draft #230), the Reviews card's churn shares (draft #229), and the Retention counts. Today this is Wilson in Python (`src/acquisition_service.py:47`). | S | No (adds output) |
| 3 | **E8** (td-20261117223416786594), plus the thin-end prior from the projection backtest | Estimates conditioned on the surface where the product was shown, trained on all showings; and the prior strength for a product with 5–15 of its own rows | The Product page (demo-script step 2: Funnel and Offer). This is what moves "projected, not yet checked" towards a passed check. Backtest finding (aito-shopify `new-product-projection-findings.md`): Aito leans on a product's few own rows harder than a weight-20 shrink, with a gap of 0.08 at k = 5. | L | **Yes, Antti's.** The estimates the page shows would change, and any change needs a fresh pre-registered run. |
| 4 | **E6** (td-20261117223416309975) | An aggregate over predictions: the count of rows with P > x, and the mean P, in one query | The Retention headline "54 of the 2,034 active customers" rated more likely than not to leave (a count of p ≥ 0.5, as the card says; not the expected number, Σp) (a decision card on the demo path), which is counted in Python today | M | No (adds a capability; the same number from the engine) |
| 5 | **E7a** (td-20261117223416558306, first half) | SQL: a conditional/`GREATEST` scalar and an aggregate expression with `GROUP BY` (`sum(max(0, …))`) | Supply's first-screen numbers ("Reorder these 83", "€14,383 at risk"), demo-script step 1. Today they're Python over rows. The whitepaper's "the analytics come from Aito" claim needs this. | M | No (adds a capability; the app's numbers equal the SQL's, as the Overview's 31 of 31 already did) |
| 6 | **E5** (td-20261117223416066405) | `_relate` over a restricted population (a nested `from`, which answers 501 today) | Patterns › Search words. Aito's own lift uses all impressions as the baseline, so it reads about 2.5× for every word, and the app works around it in Python. It also unblocks the Shopify Searches page on a real shop. | M | No (a new query form; the existing `_relate` answers are unchanged) |
| 7 | **E4** (td-20261003142449808722) | `_relate` over a numeric range or band | Retention › Drivers (tenure bands; four `_search` counts divided in Python today) | M | No (adds a capability) |
| 8 | **E3** (td-20261117223415833092) | A bootstrap, quantile or median aggregate (`_aggregate` has `$mean` and `standardError` only) | Analytics: "median €", "top tenth earns" and the profit-per-customer interval. Analytics is now under Explore, off the decision path (#228). | M | No (adds output) |
| 9 | **E7b** (td-20261117223416558306, second half) | SQL: grouped standard deviation, grouped `count(DISTINCT)`, window functions, subqueries, `ORDER BY` an aggregate | Supply's price bands and season test (lower blocks), Customers journeys, rolling NPS | L | No (adds a capability) |

## Also from this lane (not in E1–E8, relevant if the Shopify side moves to v2 collections)
- **V1, v2 hit shape and ranking parity** (aito-shopify `docs/verification/v2-verb-matrix.md`, `search-basedon-measurement.md`):
  - on a collection the same body answers differently in 12 of 51 cases;
  - anonymous search ranks worse on a collection (NDCG@10 −0.063);
  - a `_relate` without a `where` answers an empty 200.
  - **Ambientia value:** it gates a real shop on v2. **Size:** M–L. **Changes answers: yes**, since it is ranking behaviour, so it's Antti's for the defaults.
- **V2, an unseen `where` in `_recommend`** (td-20261129174837541946): v2 `_recommend` only. Flag it before any v2 move or the identity mapping (#69).

## Suggested assignment
- **First free core lane: E2.** It is small and serves both draft cards on Sunday.
- **The next: E1.** It has the largest Ambientia surface and the strongest whitepaper line.
- **E8 / the thin-end prior** waits for Antti's call on the projection question (the D4 bar and "change the prior or the query"). It is research until he decides.
- **E6 and E7a** next, because they move the first-screen numbers of Retention and Supply into the engine.

## E2: the shape of each number (dev3's question, 22.12)
E2 attaches a Wilson interval to v2 `_aggregate`'s `$mean` on a boolean column, where the proportion and its n come in one answer. For each number:
- **(a)** means one population carries the 0/1 field, so `$mean` serves it directly;
- **(b)** means two independent counts the app divides, so the app has to be restructured into (a) before the interval helps.

| Number | Where | Shape today | E2 fit |
|---|---|---|---|
| Acquisition **"Becomes regular"** (the "customers who stay" of draft #230) | `src/acquisition_service.py` `source_queries`/`source_row`: `count(customers {first_source, became_regular: {$exists: true}})` and `count(… became_regular: true)` | **(a)** One population (a source's customers with a known `became_regular`) and a boolean field. | Direct: `$mean` of `became_regular` over `{first_source: s, became_regular: {$exists: true}}`. |
| Acquisition **conversion** ("converts", first orders over a new visitor's sessions) | the same file: `sessions = count(contexts {source, surface: "landing"}) + count(contexts {source, first_order: true})`, then `wilson(first_orders, sessions)` | **(b)** The denominator is the sum of two separate counts. | It becomes (a) as `$mean` of `first_order` over `{source: s, $or: [{surface: "landing"}, {first_order: true}]}`, **only if `first_order` is a non-null boolean on every one of those rows** and the two sets don't overlap. That's a data check before the change. The app-side restructuring is ours (the aito-ecommerce-demo lane). |
| Reviews **reply shares** (the churn shares in draft #229's card: replied vs unreplied) | `src/reviews_service.py` `get_reply_effect`: four `customer_months` counts | **(a) per arm.** Each arm (`had_negative_review: true` with `review_replied` true or false) is one population with the boolean `churned_in_3_months`. | Direct per arm. **But** the card's *ratio* and its interval are a two-sample log risk ratio, widened by the design effect. E2 does not give that; it stays app-side (or becomes a later two-sample item). |
| Retention **"54 of the 2,034 active customers" rated more likely than not to leave (a count of p ≥ 0.5, as the card says; not the expected number, Σp)** | Retention service: a count of predictions over a cut | **Neither.** It counts rows by a *predicted* P, not a stored field. | Not E2. It is **E6** (an aggregate over predictions). A `$mean` of a prediction would be a mean probability, not a proportion with a Wilson interval. |

**Ownership:** `src/acquisition_service.py`, `src/reviews_service.py` and the Retention service are aito-ecommerce-demo code, in the board role `aito-ecommerce-demo`. shopify-a works that lane this sprint, so the app-side restructuring of the conversion number, and switching the shares to `$mean` once E2 lands, are shopify-a's.

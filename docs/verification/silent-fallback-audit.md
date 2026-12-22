# Silent fallbacks in aito-ecommerce-demo: an audit (22.12.2026, shopify-a)

**The CPO's ask:** the same audit platform-a ran on aito-shopify (#549, #552; aito-shopify `aitoai-extension/docs/verification/silent-fallback-audit.md`), now on this repository. Find every `except` that returns an empty or default value after an Aito or engine call, and every `.get("hits", [])` on an engine answer. Classify each:
- **(a)** an intended, labelled fallback;
- **(b)** one that should log or surface;
- **(c)** one that hides a real failure.

Fix the (c)s fail-first, and ticket the (b)s.

**The rule:** an expected decline is explicit and counted; an error is never a silent empty.

## Method

A throwaway scanner (not committed) read every `except` clause in `src/`, `scripts/` and `data/*.py`: **95 clauses**.
- 74 log, print, re-raise or answer an error status.
- **21 do none of these.** I read every one.
- Of the 74, I read the ones that log but still return a default. Only one does, and it is (a).

Then I listed every lenient read of an engine answer's rows (`.get("hits", [])`, 15 sites) and read each in context.

The frontend's 39 catch sites were read for the same pattern. 26 set an error the page shows or log it. 13 do neither: 12 storage guards, which are (a), and the panel's order count, which is (b).

`scripts/` was not read line by line: they are probes and one-off tools that print their own verdict. `scripts/feedback_patterns_prototype.py:121` has a lenient `hits` read and is a prototype.

## (c) hides a real failure: FIXED, fail-first

A 200 answer with no `hits` list was read as an empty list, so the view showed a failure as data.

| file:line (main) | what it hid | fix |
|---|---|---|
| `src/catalogue_reads.py:20` (`read_all`) | an empty or short catalogue (`products_by_sku`, every table read through it) | `hits_of()` |
| `src/demand_service.py:98, 114` (`_fetch_sales`, `_fetch_products`) | "no sales" or "no products": the demand view computed on nothing | `hits_of()` |
| `src/demand_service.py:164` (`_seasonality`) | "no seasonal lift" for a season | `hits_of()` |
| `src/recommend_service.py:120` (`get_for_you`) | "nothing to recommend" for a persona | `hits_of()` |
| `src/filling_service.py:185`, `src/review_triage_service.py:200` (`_predict_field`) | "no prediction" for a field (confidence 0) | `hits_of()` |

`src/hits_of.py` is the helper. A well-formed empty answer (`{"total": 0, "hits": []}`) passes; an answer without the list raises `AitoError` naming what was being read.

**Tests:** `tests/test_silent_fallbacks.py`. On main's readers the five reader tests fail; with `hits_of` they pass.

## (a) intended, labelled fallbacks (no change)

- **The engine readers that already fail loudly.** A missing `hits` list reaches "no `true` hit" and raises `AitoError`:
  - `product_kpi.py:162`;
  - `discount_what_if.py:105`;
  - `product_funnel.py:310`;
  - `shop_state_lifts.py:63`;
  - `shop_ranking.py:238` (`_p_true`).
- **The connectivity probe,** `aito_client.py:217` (`check_connectivity`), which answers a boolean by design.
- **The evaluation,** `eval_service.py:122`. A failed `_evaluate` becomes a result with `verdict: "fail"` and its `error` text, shown on the page.
- **Snapshots and warm-up that print what failed:**
  - `precompute.py:105` ("Aito write skipped: …");
  - `analytics_sections.py:59` (prints "warm ERR"; the section is computed again when opened).
- **The Ask tool loop,** `ask_store.py:93`. A tool error is returned to the model and shown to the person with the answer.
- **Errors that answer the request:**
  - `app.py:183` (a bad sandbox env is a 400);
  - `shopkeeper_routes.py:97, 120, 135` (400);
  - `customer_profile_routes.py:88` (no previous period: the reason is in the answer).
- **Input parsing, not engine answers:**
  - `aito_client.py:171` (an unreadable timing header);
  - `rate_limit.py:27` (an environment default);
  - `data_release_gate.py:73`;
  - `backtest_shopify.py:154`;
  - `uci_cleaning.py:61` ("dropped: quantity not a number");
  - `uci_xlsx.py:56`.
- **Build info,** `build_info.py:42`. Local development with no git reports `source: "unknown"`.
- **Frontend:** the session-storage and local-storage guards in `lib/sandbox.ts`, `lib/shopkeeper.ts`, `lib/tour.ts`, `lib/demo-mode.ts` and `components/shell/Tour.tsx`. A private window works without storage.

## (b) should log: ticketed, not changed

All of these degrade to a correct answer (recompute, or the committed snapshot), but a flapping or unreachable Aito leaves **no trace**:

1. **`src/cache.py:212`.** The L2 cache read through Aito swallows `AitoError` and malformed rows, and `result.get("hits", [])` at :196 treats a malformed answer as a miss. The miss is correct (the value is recomputed), but log a WARNING with the error class.
2. **`src/cache.py:243`.** The background persist of a cache row swallows `AitoError`. Log it, or the persistent cache silently stops working.
3. **`src/precompute_store.py:176`.** `configure` swallows `AitoError` for a read-only key, which is intended, but also for an unreachable Aito. Log the second case.
4. **`src/precompute_store.py:231` (and `:218`).** A failed or malformed snapshot read from Aito falls back to the committed JSON with no log line, so a view can serve an older snapshot while Aito errors. Log a WARNING naming the snapshot and the error class. `:242`, an unreadable committed file, returns `None`, and the caller decides.
5. **`frontend/components/shell/AitoPanel.tsx:167`.** The order count in the panel `.catch(() => setOrders(null))` silently drops the count. Log the error to the console.
6. **Counted, not just logged.** As in the aito-shopify audit's item 8, these degrades have no counter. A shared "declined" count on the health endpoint is the "explicit and counted" half of the rule.

## Not audited

`scripts/` line by line (see Method), and the generated-data builders in `data/` beyond their `except` clauses.

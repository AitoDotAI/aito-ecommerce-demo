# Verification: the KPI dashboard (ADR 0065)

**Date:** 2026-12-24 · **By:** shopify-a (agent), adversarial: the run tries to break the page, not to confirm it · **Re-run:** `./do verify-kpis`
(`CHROME_PATH` names a Chrome; on NixOS the system one) · **Result:** 57 checks, 0 failed, after two failures it found were fixed (below).

## What ran, and what it does NOT prove

- **The page:** the static export of `/kpis/` in headless Google Chrome 158.0.8127.36 (the system one; Playwright's own
  download cannot run on NixOS), 1400×1000 and 375×812.
- **The API:** the real routes (`src/kpi_routes.py` over `src/kpi_answers.py`) on loopback, from `scripts/kpi_verify_server.py`. Their reads are
  answered from the generated data files in `data/` (the rows the demo loads into Aito), so **every counted and arithmetic number on the
  screenshots is the generated shop's real number**: the cards, the sparklines, why it moved, the seasonal forecast.
- **NOT Aito:** the three answers that need Aito's predictions come from the test fakes (`tests/test_kpi_drivers.py`,
  `tests/test_kpi_actions.py`): churn's drivers, churn's forecast ("about 3 of 5 active customers") and the actions ("best for 2 of 4"). Those
  numbers are fixtures, not the shop's. The page's handling of them is what is verified. A run against an engine with the release loaded is a
  separate step (a slot), not done here.
- Every other `/api` call of the shell is answered 404, so nothing reached Aito or a shared host. That is why the screenshots show the banner
  "Sandbox: not served in this verification": an artifact of the stub, not of the page.
- The first-visit tour is marked seen before each load; otherwise it covers the panel in every screenshot.

## Attempted

| # | Scenario | Checks |
|---|---|---|
| 1 | Cold load of `/kpis/` | five cards in the plan's order, each with a sparkline; each card's number equals the API's latest value (revenue €90,843, margin €23,775, orders 1,201, average order €75.64 for April 2026; churn 23.9 % for January 2026, the last month whose follow-up is known); four panel blocks in order, each with a kind badge; no console errors other than the stub's 404s |
| 2 | Each KPI opened from the URL | for each of the five KPIs and each of the four blocks: the block shows the API's answer when it has one, and **the API's own reason** when it answers `available: false` (20 checks); the "what is unusual" line of why it moved says it is not available, with the reason |
| 3 | Choosing a segment (pets: dog) | the URL carries it; all five series requests and the panel's eleven requests carry it; the revenue card shows the segment's revenue; why it moved for a pets segment is split by channel only |
| 4 | A pasted link, back and forward | `?kpi=churn&segment=pets:cat` cold selects both; back and forward step through two KPI choices |
| 5 | Wrong choices in a link | `?kpi=profit` falls back to revenue; `?segment=pets:hamster` shows the API's refusal listing the real values |
| 6 | Faults injected | a 502 engine error on `/drivers` shows in that block with the route and the message, and the other three blocks still answer; a 503 short read on margin's series shows the route and the KPI instead of a blank grid |
| 7 | Phone width 375 px | no sideways scroll |
| 8 | Wording, over all five KPIs × (whole shop, channel: email) | no view claims a lead; every probability carries its basis ("9 of 9 replayed months were above this month (P = 1.00, from few months: not a certainty)"); no "undefined" or "NaN" |

## Failures found, and fixed in this PR

1. **An engine error read "[object Object]".** The KPI API answers errors as `{"error": {"code", "message"}}` (its pinned contract); the
   shared `apiFetch` took `error` as a string. Fixed in `frontend/lib/api-error.ts` (`serverErrorMessage`, used by `apiFetch`): a string is shown
   as it is, an object by its `message`, and one without a message by its JSON, never dropped. Tests: `frontend/tests/api-error.test.mts`
   (written failing first). Other pages' string errors read as before.
2. **Internal wording on the page.** Reasons from the API said "requested from the accounting lane" and "which is built next" (stale), and
   two used the raw key ("aov is a ratio"). Reworded in `src/kpi_answers.py` for a shop owner; the why, for the code's reader, is a comment.
   The canned API fixture changed in values only: its shape fingerprint is unchanged, so `schema_version` stays 1.

Also seen and left as it is: the change from a year earlier is large (revenue +285 %) because the generated shop starts in January 2025 and
grows; it is the data, worded correctly.

## Screenshots

`docs/verification/kpi-dashboard/`: `01-revenue.png` (cold load), `02-<kpi>.png` (each KPI's panel), `03-segment-dog.png`,
`05-unknown-segment.png`, `06-engine-error-in-a-block.png`, `07-phone.png`.

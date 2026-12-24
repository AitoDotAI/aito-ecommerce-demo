# Verification: the KPI dashboard (ADR 0065)

**Date:** 2026-12-24 · **By:** shopify-a (agent), adversarial: the run tries to break the page, not to confirm it · **Re-run:** `./do verify-kpis`
(`CHROME_PATH` names a Chrome; on NixOS the system one) · **Result:** on fixtures 57 checks, 0 failed, after two failures it found were fixed
(below); **on a live engine 62 checks, 0 failed** (section "Live Aito"), and one finding about the churn forecast that is Antti's to decide.

## What ran, and what it does NOT prove

- **The page:** the static export of `/kpis/` in headless Google Chrome 158.0.8127.36 (the system one; Playwright's own
  download cannot run on NixOS), 1400×1000 and 375×812.
- **The API:** the real routes (`src/kpi_routes.py` over `src/kpi_answers.py`) on loopback, from `scripts/kpi_verify_server.py`. Their reads are
  answered from the generated data files in `data/` (the rows the demo loads into Aito), so **every counted and arithmetic number on the
  screenshots is the generated shop's real number**: the cards, the sparklines, why it moved, the seasonal forecast.
- **NOT Aito in the first run:** the three answers that need Aito's predictions come from the test fakes (`tests/test_kpi_drivers.py`,
  `tests/test_kpi_actions.py`): churn's drivers, churn's forecast ("about 3 of 5 active customers") and the actions ("best for 2 of 4"). Those
  numbers are fixtures, not the shop's. The page's handling of them is what that run verifies; the live run below replaces them with Aito's.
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

## Live Aito (2026-12-24, 11:36–11:49Z)

The same checks with the three Aito blocks answered by a real engine (`scripts/kpi_verify_server.py --live-aito`: the app's own `AitoClient`,
nothing faked).

- **Engine:** the source-built local engine `2.12.2-dev+095f0b600935` on 127.0.0.1:9171, env `ecommerce-rnd`, under heavy.sh (HEAVY_MB 2000),
  in a slot the CPO approved; stopped by its recorded pid. The free image could not hold `customer_months` (27,003 rows, over its 10,000 per
  collection), and a sample would have changed the scores.
- **Data:** the generated `customers` (3,000), `customer_months` (27,003), `customer_actions` (5,651) and `action_contexts` (2,999), loaded with
  `src.data_loader --tables=… --refuse-master`; the counts were read back equal to the files.
- **Result:** 62 checks, 0 failed (the 57 above, plus each KPI panel's measured time to ready). `KPI_SHOTS=kpi-dashboard/live
  KPI_TIMEOUT_MS=90000` re-runs it; screenshots in `docs/verification/kpi-dashboard/live/`.

What Aito answered:

| Block | Answer |
|---|---|
| Top drivers (churn) | tenure 18 months or more: churn 60 % against the shop's 32 % (n 635); under 6 months: 10 % (n 1,052). Pets, region, dog size and diet: no effect, and the block says so |
| Next month (churn) | about 107 of 2,034 active customers expected to stop ordering in the next three months (90–124 if customers leave independently); 55 more likely to leave than not. Dog households: about 7 of 335, none likely |
| Top actions (churn) | for the 20 likely leavers with the most spend at risk: a personalised ad is best for 10 (+€128 over no action in all), a €10 voucher for 6 (+€71), an apology with €5 credit for 3 (+€61). Dog households: no likely leaver, and the block says so |

**Time:** the churn panel was ready 5.4 s to 12.5 s after a cold load (two runs). The forecast and the actions each score every active
customer (2,034 `_predict`s in batches of 100): 6.2 s and 4.5 s when asked alone. The other panels' 5 s is this verification server's own
cost (one process paging the data files), not a production figure.

### Finding: the churn forecast's Σp undercounts (Antti's decision)

The forecast adds up each customer's probability, so the probabilities must be right on average, which the model check (accuracy 0.91)
does not test. `scripts/kpi_churn_calibration.py` scores every buyer of a month with the production query, learning only from months whose
follow-up had ended (as Evidence › Model checks does), and compares Σp with how many did go three months without an order:

| Learned up to | Tested on | Buyers | Actually silent 3 months | Σp | 95 % range | Actual ÷ Σp |
|---|---|---|---|---|---|---|
| 2025-08 | 2025-11 | 651 | 107 | 100.2 | 87–113 | 1.07, inside |
| 2025-09 | 2025-12 | 762 | 140 | 120.5 | 106–135 | 1.16, above |
| 2025-10 | 2026-01 | 896 | 214 | 157.7 | 142–173 | 1.36, above |

The shortfall grows as churn rises month by month (9 % of July 2025's buyers, 24 % of January 2026's): the model learns from earlier, calmer
months. So "about 107" is likely an undercount, and its range, which assumes independence and a right p, is too narrow. Nothing is changed
here: the semantics of a published prediction are Antti's. The options are in the verdict (`docs/notes/2026-12-24-bi-dashboard-verdict.md`).
The same scores feed Retention's "likely to leave" count.

**Repeatable, and the same on a 10k subset (CPO's condition, 11:50–11:52Z).** The backtest gives bit-identical probabilities on a repeat
(a hash over every row's p: `p_sha256` in the script's output). Because its queries only read buyer rows up to the test month, it was run
again after replacing the env's tables with just those rows (customers 3,000 and customer_months 7,062, under the free image's caps): every
row's p was identical to the full load's in all three test months (Σp 157.69245992908367, 120.5449557400159 and 100.15666945718138 both
times). So on this engine the subset changes no answer, and the backtest can be repeated on a free v2.14.1 image. **Not yet run on v2.14.1:**
the container start was not approved at the terminal; the finding above is from 2.12.2-dev+095f0b600935, two releases old.

## Session dry run (2026-12-24, 18:50–19:07Z)

The session script (`docs/kpi-dashboard-script.md`) walked in headless Chrome 158 by `frontend/scripts/kpi-session-dryrun.cjs`.
- **Engine:** the local source engine `2.12.2-dev+095f0b600935`, loopback, env `ecommerce-rnd`, holding the 8 generated tables (counts read
  back equal to the files), in a CPO slot; stopped by its recorded pid.
- **Server:** `kpi_verify_server.py --live-aito --live-reads --warm` at #250's head. Its warm-up printed
  `warm: kpi churn scores (7549 ms, 2034 customers)` before the first walk.
- **Screenshots:** `docs/verification/kpi-dashboard/session-dryrun/`.

| Step | Ready (3 walks) | What the page said |
|---|---|---|
| Cards, cold tab | 0.88 / 0.77 / 0.75 s | five cards, each **Counted**: revenue €90,843 (April 2026), margin €23,775, orders 1,201, average order €75.64, churn 23.9 % (January 2026, of 896 buyers) |
| Revenue panel | with the cards | why it moved **Counted** (−€4,906 from March, split by channel and pet household); drivers and actions **Not available** with their reasons; next month **Arithmetic** (about €106,976, range €90,920–€137,958) |
| Churn panel, after a click | 0.16 / 0.11 / 0.15 s | drivers: tenure 18+ 60 % against 32 % (n 635), under 6 months 10 % (n 1,052); next month: "55 of 2,034 active customers are more likely than not to stop ordering in the next three months"; actions: personalised ad best for 10 of 20 (€128.00 over no action), €10 voucher 6 (€70.58), apology and €5 credit 3 (€61.45) |
| `?kpi=churn&segment=pets:dog`, cold tab | 0.50 / 0.49 / 0.48 s | next month 0 of 335; actions "No customer in this selection is more likely to leave than not"; drivers by segment not available, said so |

No console errors other than the stub's 404s. The timings are from the last three walks (19:06Z: the fixed page, and a walker that waits for each
block to hold the chosen KPI's OWN answer, `data-answer-kpi`). An earlier walker read the churn panel as ready in 0.03 s, because for one
frame after the click the blocks still held revenue's answers. Earlier walks also gave cold-tab outliers of 5.5–5.8 s, consistent with the
Google-hosted fonts (finding 2).

### Changed for the session

- **The expected leavers are off the screen.** The churn forecast block shows only the likely count (`churnForecastText`, `lib/kpi.ts`;
  test in `frontend/tests/kpi.test.mts`, written failing first). The API still returns Σp and its interval, so showing them again is a page
  change once Antti decides (verdict, option a). The earlier screenshots in `live/` show the old sentence.
- The side panel's text no longer says "Aito's expected leavers for churn" (`lib/panel-content.ts`).

### Found

1. **The page fetched its first screen twice.** A cold `/kpis/` sent every `/series`, plus revenue's `/drivers`, `/forecast` and
   `/actions`, twice, about 80 ms apart (a browser request log). The answers are the same, but the engine gets double the first-screen reads.
   It also flickers: in `3-churn.png` "Why it moved" is back to its loading placeholder after it had answered (the walk read it as "Not available: Churn is a ratio…" a moment before). It was in #249's page.
   **Fixed (8ef38b1):** the series depended on `/choices` arriving, and the panel's effect on the latest month, so each re-ran. Now the series
   depend on the segment only, and why it moved has its own effect. Answers that arrive after the choice has changed are dropped. Test,
   written failing first: `kpi-dashboard-verify.cjs` "a cold load asks each answer once". It failed with every series and revenue's drivers,
   forecast and actions ×2, and passes after the fix (10 requests, down from 18). The fixture run: 63 checks, 0 failed.
2. **The web fonts come from fonts.googleapis.com.** The walker first measured the cards at 6.8–10.5 s, because Playwright's default
   navigation waits for the load event, and so for the fonts, while the data had arrived by 1.2 s. Timed from the first response instead,
   the cards are ready in about 0.9 s, with one outlier at 5.8 s. A slow network in the room could hold the first screen the same way; the
   script says to load the page once beforehand.
3. **The first screen is not cached** (series and why it moved are read on every load). That costs about 0.6 s from the API on a warm
   engine, so nothing is to be done for the session.

# Verification: the Shop's search shows that it works, and ranks few matches once

- **Date:** 2026-12-27. **Branch:** `fix/shop-search-wait-and-speed` (#258), td-20261227142632345041.
- **Pass:** hand-driven adversary (the CLAUDE.md gate; `./do verify` is not wired). Real Chrome against the built static frontend, served
  from `frontend/out/` on loopback, with **every `/api` call stubbed**. The script is `shop-search-wait/check.mjs`.

## What changed
- While it searches: a readable message, placeholder cards, and "Searching…" on the button. It was one small grey line over an empty area.
- Nothing found: the page says so and what to try, in normal text.
- A search doesn't ask for the hidden product grid again; after a failed grid or a failed search, Search asks again.
- API: when the words name 24 products or fewer, one `_recommend` instead of two.

## What this pass can and cannot say
- The answers are stubs with a delay of 1.2 s, so this shows the page's behaviour, **not how fast the live search is**.
- That one ranking gives the same results in the same order as two is checked elsewhere: `tests/test_shop_search.py` on a fake Aito, and
  `scripts/probe_shop_search_once.py` in CI on real engines, v2.12.0 and v2.13.3, with a sample of the release: 368 searches, all the
  same, 20 of them with products left out by a household's diet rule. Newer engines were not tried.
- Only Chrome was tried, and no screen reader: check 27 says that the message is a status region, not how it is read out.

## Scenarios (27 scripted checks, all pass after the fix below)
| Checks | Scenario |
|---|---|
| 1-6 | A search: placeholders, the button, the results, one grid request in all, the panel's query |
| 7-10 | Nothing found, then Clear: the grid returns without a request, and its query to the panel |
| 11 | Adding to the cart during a search asks for the grid once (it holds the cart) |
| 12-16 | A failed grid, a failed search, and searching again after each; a link to a search |
| 17-18 | A slow answer to earlier words, and Clear while it searches: the late answer is ignored |
| 19-20 | Back and Forward |
| 21-23 | Only products the shopper can't be offered; markup and `&` in the words; only spaces |
| 24-25 | A phone (390 px): a 205-letter word, and the placeholders on the first screen |
| 26-27 | Reduced motion; the message is a status region |

On main at 358f5f3, 6 of the first 14 checks fail (2, 3, 5, 7, 9, 11). Checks 15-27 were written later and not run there.

## Found and fixed during the pass
- On a phone, a very long word in the message made the page 1,212 px wider than the screen. It now breaks.

## Known limits
- After a failed grid, the browser's Back button doesn't ask for it again; Search and Clear do.

## Addition 2026-12-27: singular and plural, and "Picked for you" under an empty search
- Branch `feat/shop-search-forms`, the same script and method (stubbed answers, real Chrome). Checks 7, 8 and 21 now expect the grid under
  the message, without a new request; 8b is new: the panel still shows the search that found nothing. All 28 pass.
- That "treat" finds what "treats" finds, and that no product is lost or gets another text lift, is checked on real engines (v2.12.0 and
  v2.13.3) by `scripts/probe_shop_search_once.py`.

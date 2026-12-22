# Verification: navigation regrouping (the (b) moves of "every screen a decision")

- **Date:** 2026-12-22.
- **Branch:** `feat/nav-explore-how-it-works`.
- **Proposals:** `docs/notes/decision-per-screen-proposals.md` (#227).
- **Pass:** hand-driven adversary (the CLAUDE.md gate; `./do verify` is not wired). A real Chrome ran against the built static frontend (`next build` with `output: "export"`, served from `frontend/out/` on loopback), with **every `/api` call stubbed to 503**. The script is `nav-regrouping/check.mjs`, and the screenshots are in `nav-regrouping/`.

## What changed
- **"Shop" is now "The storefront".** It is the shopper's side, not an owner view.
- **Analytics (`/customers`) moved** from "Run the shop" to a new **Explore** group. It is a segment builder, not a view that ends in a decision.
- **The "Evidence" heading is now "How we know".** Its "For developers" group is now **How it works** (Query patterns).
- **"Personalised search" is now "Search (earlier query)".** That page measures the earlier Smart Search query, not the search the Shop ships (`docs/notes/2026-10-24-site-review.md`).
- **The link from Analytics to the prototype `/feedback-patterns/` is gone.** The page still opens by its address.

No route, page, data or number changed. The decision cards, option (a) of the proposals, wait for Antti.

## What this pass can and cannot say
- With the API stubbed, the pages show their error states. That is enough for this change, which is the navigation only: groups, labels, links, the active entry, the tour and the narrow layout.
- **It cannot say whether the feedback-patterns link was gone from a rendered Analytics page.** That component renders only with data. The absence of the link is proved on the source instead, by `frontend/tests/nav-groups.test.mts`.

## Scenarios tried (15 scripted checks, all pass)
| # | Scenario | Result |
|---|---|---|
| 1 | Headings are "360° intelligent ecommerce", then "How we know"; no "Evidence" heading | pass |
| 2 | "The storefront" holds only Shop | pass |
| 3 | "Run the shop" no longer lists Analytics (Overview, Patterns, Product, Reviews, Acquisition, Supply, Retention) | pass |
| 4 | "Explore" holds only Analytics | pass |
| 5 | "How it works" holds Query patterns | pass |
| 6 | The personalised-search entry says it is the earlier query | pass |
| 7 | No link is listed twice; still 19 entries | pass |
| 8 | Every navigation entry opens a built page, not the 404 page | pass |
| 9 | On `/customers` the one active entry is Analytics, in the Explore group | pass |
| 10 | No link to `/feedback-patterns/` on the Analytics page (weak with a stubbed API; see above) | pass |
| 11 | `/feedback-patterns/` still opens by its address (unlinked, not removed) | pass |
| 12 | A first visit (fresh browser context, no storage) still opens the tour dialog, "1 of 3" | pass |
| 13 | At 390×844 the opened menu shows the new groups | pass |
| 14 | At 390×844 there is no horizontal page scroll | pass |
| 15 | No 404 response while navigating, including the favicon fixed in #226 | pass |

## Found in this pass
1. **"Personalised search (earlier query)" wrapped to two lines** beside its "Synthetic" badge (desktop). It was shortened to "Search (earlier query)" and the pass was rerun. `01-sidebar-desktop.png` is after the fix.
2. **Two checks first failed on the test, not the app.**
   - The active entry's text includes its icon.
   - The tour check reused a browser context that had already marked the tour seen (`ecom.tourSeen`).

   Both checks were corrected, and they now assert the specific thing (the group of the active entry; the tour dialog and its step count).

## Screenshots
- `nav-regrouping/01-sidebar-desktop.png`: the sidebar with the new groups.
- `nav-regrouping/02-analytics-under-explore.png`: `/customers`, with Analytics active under Explore.
- `nav-regrouping/03-first-visit-tour.png`: a first visit, with the tour open.
- `nav-regrouping/04-mobile-menu.png`: 390×844, with the menu open.

## Rerun
```
cd frontend && npx next build && (cd out && python3 -m http.server --bind 127.0.0.1 18731 &)
CHROME_PATH=<chrome> PLAYWRIGHT_MODULE=<dir of playwright-core> node ../docs/verification/nav-regrouping/check.mjs http://127.0.0.1:18731 <shots dir>
```

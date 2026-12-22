# Verification: the Acquisition decision card ("which source to grow, by the customers who stay")

- **Date:** 2026-12-22.
- **Branch:** `feat/acquisition-decision-card` (a DRAFT, held for Antti's pick on 27.12).
- **Proposal:** `docs/notes/decision-per-screen-proposals.md`, Acquisition (a).
- **Pass:** hand-driven adversary. A real Chrome ran against the built static frontend (`next build` export, served on loopback) with every `/api` call stubbed. The script is `acquisition-decision/check.mjs`, and the screenshots are in `acquisition-decision/`.

## What the card does
It heads the sources card and **replaces the old lead sentence**. That sentence ended "spend on what keeps them", a spend recommendation the shop has no data to back.

The card ranks the sources by **the customers who stay**. That is the page's own "Becomes regular": 3 or more orders in the first 6 months, a Wilson 95 % interval.
- **A lead** ("X brings the customers who stay") is stated only when the top source's interval is clear of the next one's. Otherwise the card says "No source clearly keeps more of its customers".
- **The best converter** is contrasted when it is a different source.
- **The ranking line** says why it doesn't rank by spend: "The shop has no spend data, so this ranks by customers kept, not by return on spend."
- **No new number, threshold, ROI or euro.**

## What this pass can and cannot say
- The stubs are shaped like the real `/api/acquisition` answer, but their numbers are made up. The pass checks the branching, wording and layout, not PetNord's real ranking.
- The "Sandbox: stub" banner in the screenshots comes from the stubbed API.

## Scenarios tried (11 scripted checks, all pass)
| # | Scenario | Result |
|---|---|---|
| 1 | Clear lead (Organic 17–25 % vs Paid 7–12 %): "Organic search brings the customers who stay", with the page's label, not the raw id | pass |
| 2 | Its share, interval and n: 21 %, 17–25 %, 400 customers | pass |
| 3 | The best converter is contrasted: Paid search converts 4 %, 9 % stayed | pass |
| 4 | The ranking line lists the sources by who stays | pass |
| 5 | No spend, ROI or euro claim on the page (the stated absence of spend data aside) | pass |
| 6 | The old "spend on what keeps them" sentence is gone | pass |
| 7 | The sources table still renders | pass |
| 8 | Overlapping intervals (Email 13–29 % vs Organic 17–25 %): no lead claimed, all three ranked | pass |
| 9 | Fewer than two comparable sources: no decision; the table still shows | pass |
| 10 | The endpoint fails (500): no card; the page shows its error | pass |
| 11 | 390×844: no horizontal page scroll (the table scrolls inside its card) | pass |

## Found in this pass
- **Checks 1–2 first failed on the scenario, not the card.** With Email in the data its interval overlaps Organic's, and the card rightly claimed no lead. The scenarios were split: two sources for a clear lead, and three for the overlap.
- **The `lead` sentence's "spend on what keeps them"** was a spend claim without spend data. It is replaced, not repeated.

## Screenshots
- `acquisition-decision/01-clear-lead.png`
- `acquisition-decision/02-no-clear-lead.png`
- `acquisition-decision/03-mobile.png` (390×844, the overlap case)

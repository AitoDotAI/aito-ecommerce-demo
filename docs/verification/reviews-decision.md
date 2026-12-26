# Verification: the Reviews decision card ("which bad experiences to answer first")

- **Date:** 2026-12-22.
- **Branch:** `feat/reviews-decision-card` (a DRAFT, held for Antti's pick on 27.12).
- **Proposal:** `docs/notes/decision-per-screen-proposals.md`, Reviews (a).
- **Pass:** hand-driven adversary. A real Chrome ran against the built static frontend (`next build` export, served on loopback) with every `/api` call stubbed. The script is `reviews-decision/check.mjs`, and the screenshots are in `reviews-decision/`.

## What the card does
It sits above the four sections, and it reads only the page's own numbers:
- the reply comparison (`/api/reviews/reply-effect`, whose verdict comes from its own 95 % interval);
- the churn section's lift for having written a negative review.

The card says:

| Verdict | Card |
|---|---|
| fewer leave | **"Reply to negative reviews first"**: the churn shares from the counts, the ratio and its interval, the negative-review lift when its interval clears 1, and a link, "Open Review triage →". |
| a tie | **"No reply rule yet"**: the data doesn't show whether replying changes who leaves. No link. |
| more leave | **"Replies are not keeping customers"**: no instruction to reply, and no link. |

- No new number is computed beyond the two churn shares the counts give.
- No "How well?" link: no evidence page measures this decision. `DecisionCard`'s evidence link is now optional; the Supply and Retention uses are unchanged.

## What this pass can and cannot say
- The stubs are shaped like the real answers, but their **numbers are made up**. So the pass checks wording, branching and layout, not what Aito returns for PetNord.
- The "Sandbox: stub" banner in the screenshots is a product of stubbing every `/api` call; a visitor doesn't see it.

## Scenarios tried (13 scripted checks, all pass)
| # | Scenario | Result |
|---|---|---|
| 1 | fewer leave → "Reply to negative reviews first" | pass |
| 2 | Its shares are the stubbed counts (10 % vs 16 %), with ×0.62 (0.45–0.85) | pass |
| 3 | It carries the negative-review lift (2.1×, 1.6–2.8) | pass |
| 4 | The action links to Review triage | pass |
| 5 | No "How well?" link | pass |
| 6 | Clicking the action opens Review triage | pass |
| 7 | a tie → "No reply rule yet", with the reason and no action link in the card | pass (after fixing the check: the sidebar has its own Review triage entry) |
| 8 | more leave → says so, never "Reply … first", no action link | pass (same fix) |
| 9 | No clear negative-review row → that sentence is left out | pass |
| 10 | The reply comparison fails (500) → no decision card; the page shows its error | pass |
| 11 | The four existing sections still render under the card | pass |
| 12 | 390×844: no horizontal page scroll | pass |
| 13 | 390×844: the card fits the viewport width | pass |

## Found in this pass
- The action read **"Open these in Review triage"**, which promised a filtered list that Review triage doesn't open. It now reads "Open Review triage →".
- Checks 7 and 8 first counted the sidebar's "Review triage" link; they are now scoped to the card.

## Screenshots
- `reviews-decision/01-fewer-leave.png`: the card with the action.
- `reviews-decision/02-tie.png`: no rule, no action.
- `reviews-decision/03-error.png`: the reply comparison failing.
- `reviews-decision/04-mobile.png`: 390×844.

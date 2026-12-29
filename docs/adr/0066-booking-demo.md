# ADR 0066: A booking demo: which venues to propose to a meeting request, and which extras to add

**Status:** Proposed
**Date:** 2026-12-29
**Deciders:** Antti Rauhala (CPO reads before anything merges to a deployable branch)

## Context

A meeting-and-event booking platform receives requests for proposals ("100 people, Bangalore, 1 October")
and answers each with a few venues or packages and some extras. Two repeating decisions follow, both with a
history of earlier proposals and whether the buyer accepted them:

1. Which venues to propose, and how likely is each to be accepted?
2. Which extras (audio-visual, breakout rooms, airport transfer, ...) to add to the proposal?

The demo shows both on one screen, on generated data only (fictional venues, no customer name). A quiet
repeat-buyer view and the price a buyer would accept are later; (1) and (2) working beat all four.

The data is generated so that the answers are *known*: the generator draws acceptance from a closed-form
probability with named, planted patterns. That lets the demo score its ranking against the truth on held-out
requests, including venues the earlier proposing rule rarely chose, which outcomes alone cannot show.

## Aito usage

`_recommend` under a condition ranks items with much history too low (engine fault td-20261227135637707956,
v1 and v2). The demo therefore does not use it. Candidates come from a hard filter, then Aito predicts the
outcome per candidate, all in one `_batch`:

- Candidates: `_search` on `venues` with `{"city": <city>, "capacity_max": {"$gte": <group size>}}`: capacity is a
  filter on the real number, never on a band.
- Venue acceptance: `_predict` on `proposals`, `predict: "accepted"`, `where` = the request's features plus the
  candidate, in two forms that the evaluation compares and the page labels:
  (a) by id: `{"venue": "<id>", ...}`;
  (b) by the venue's own properties through the link: `{"venue.type": ..., "venue.price_band": ..., "venue.outdoor": ..., ...}`.
  Form (b) is what answers for a new venue with few or no proposals.
- Extras: `_predict` on `proposal_extras`, `predict: "added"`, `where` = request features, venue type, one per extra.
- Evidence: `$p`, `$why`, and the count of similar proposals behind each answer. A candidate whose support is
  thin goes into a "not enough history" list instead of the ranking.

Numbers that Aito conditions on are stored as bands (`size_band`, `lead_band`, `price_vs_budget`, `fill_band`),
because a band edge must not make the answer jump: at 100 and 101 people the page asks the two nearest bands
and interpolates between band centres on the real size. The evaluation checks that no step exceeds a bound.

## Decision

A new package `booking_demo/` in this repo, with its own data directory, generator, report, evaluation and a
hidden route `/booking` (not in the navigation). It reuses `AitoClient` and `./do`. No deploy. The hidden route
is still public if the demo is deployed, so nothing merges into a deployable branch until the CPO has read it.

**The world** (`booking_demo/truth.py`, one function, no learning): acceptance probability is a logistic of
- a smooth fill effect (group size over venue capacity: too empty and too cramped both lose),
- price against budget (over budget costs, more for associations),
- venue type x event kind affinity,
- the rain rule: *outdoor venues lose in a rainy season*, from a small climate table by city and month, one rule
  for every city (Bangalore in October is rainy; Dubai is not),
- lead time (short lead hurts venues that book out, such as resorts),
- two nulls that must not show: the venue's rating and one decoy extra.
Extras have their own planted effects (AV with size at conferences, breakout rooms for workshops, gala dinner
for incentives, airport transfer for international buyers, team activity unless outdoors in the rain).

**The log is biased on purpose:** an earlier rule proposed one to three venues per request, favouring popular and
cheap venues, so some venues were rarely proposed and six are new (at most five proposals). The generator keeps
the full truth for every candidate in an answer key (outside the loaded tables), so a ranking is scored on all
candidates, not only the proposed ones.

**Split:** 80 % of requests train, 20 % held out (by request id). The bar is in `booking_demo/BAR.md`, committed
before the first scoring run.

## Acceptance criteria

- [ ] A user can enter a request (people, city, date, event kind, buyer type, budget) and see ranked venues, each
      with the probability of acceptance, the number of similar proposals and a plain-words reason.
- [ ] The same screen lists extras to add, each with its probability and reason.
- [ ] A venue or an extra the data does not support is not ranked; it appears in a "not enough history" list.
- [ ] The page states which form it used for a venue: by id, or by the venue's properties.
- [ ] 100 and 101 people give nearly the same answer; a venue whose capacity is below the group is never shown.
- [ ] If the engine is unreachable, a recorded run is shown and labelled as recorded.
- [ ] On held-out requests the ranking meets `BAR.md`; if it does not, the evaluation says so and the page shows no accuracy figure.

## Demo impact

A new, separate demo path for a different vertical. `docs/demo-script.md` gets a section only when the page
exists. The e-commerce demo paths are unchanged.

## Out of scope

The price a buyer would accept, quiet repeat buyers, any real customer data or name, a deploy, a published accuracy
figure, and a general booking product.

## Consequences

**Good:** the answers can be scored against a known truth; thin-history venues are handled on purpose.
**Bad:** a generated world is only as realistic as its planted rules; independent acceptance per proposal is a
simplification (a real buyer accepts one).

## Notes

Engine for internal runs: a source build of tag v2.14.3 (873ba6a789) from a clean worktree, through `heavy.sh`,
loopback port 9031, generated data only.

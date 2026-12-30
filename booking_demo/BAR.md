# Bar for the booking demo (internal, PROPOSED; committed before the first scoring run)

Setup: world seed 42 is for development. The final check runs once on seeds 101, 102 and 103, never looked at before.
Held-out = 20 % of requests, split by request id. Candidates = venues in the request's city whose `capacity_max`
is at least the group size (the real number). Truth P comes from `booking_demo/truth.py` and is in the answer key only.
Baselines are fitted on the training requests only: B1 the venue with most accepted proposals overall; B2 the venue
with most accepted proposals in the same city among those that fit; B3 the cheapest that fits. B = the best of the three
on the measure at hand.

| # | Measure | Bar |
|---|---|---|
| M1 | hit@3: the planted best candidate is in the model's top 3 | model >= B + 0.10 |
| M2 | mean Spearman, model P against truth P over the candidates | model >= B + 0.10 |
| M3 | Brier of P(accepted) on held-out logged proposals | better than the constant training rate |
| M4 | venues the earlier rule rarely proposed (bottom quartile of training proposals): hit@3 on requests whose planted best is one of them | model >= B + 0.10 |
| M5 | new venues (<= 5 proposals): Spearman among them, form (b) properties vs form (a) id | report both; the page uses the better one; (b) >= 0.5 |
| M6 | smoothness: P at 100 vs 101 people, every candidate of 20 sampled requests; largest step over sizes 10..400 | at 100 vs 101 <= 0.02; any step <= 0.05 |
| M7 | nulls: venue rating (mean |P difference| across rating terciles, all else equal); decoy extra | <= 0.02; the decoy within 0.03 of the base rate and not shown |
| M8 | rain rule: outdoor candidates, Bangalore October against January, same request | model drop within 0.07 of the truth's drop |
| M9 | extras: precision@3 against the truth's top 3 | model >= most-popular-extras + 0.5 extras on average |

A measure that misses is reported as missed. No accuracy figure goes on the page. Changing a number here after a
scoring run is a new, dated version of this file, not an edit.


---

# Version 2, 2026-12-29 (before any scoring run; supersedes the table above where it differs)

The first scoring run has not happened. Changes, on the CPO's review:

1. About eight venues a city, fewer after the capacity filter, so a top 3 is easy. Every hit@3 (M1, M4) is reported beside what
   a random order gets (the mean of min(1, 3/k) over requests with k fitting candidates), and the bar is on the gain over the best
   baseline AND over random. A measure without that weakness is added:
   **M1b regret**: mean truth P of the model's first choice, against the best baseline's first choice and the best possible (the
   planted maximum). Bar: the model closes at least 50 % of the gap between the best baseline and the best possible.
2. M5 (form (a) by id or (b) by the venue's properties): the choice is made on seed 42 only. Seeds 101-103 check it and do not choose.
   M5 is given over the three check seeds together, as a rank correlation with an interval (bootstrap over the new venues' candidates),
   not as one number on six venues.
3. Every number says what it rests on. Requests and venues counted: M1/M1b/M2 rest on the held-out requests that have two or more
   fitting candidates; M3 on all held-out logged proposals; M4 on the held-out requests whose planted best is a bottom-quartile
   venue (count printed; if fewer than 30, the number is reported as not enough to judge); M5 on the new venues' candidates over the
   three check seeds; M6 on 20 sampled requests x their candidates; M7 on the held-out proposals per rating tercile and on the extras rows;
   M8 on the outdoor candidates of Bangalore requests with both months asked; M9 on the held-out accepted proposals.
4. The page words a probability as "chance that this proposal is accepted". Several venues side by side are not alternatives that
   sum to one: a buyer accepts one proposal of several. The evaluation does not score the page as a choice model.

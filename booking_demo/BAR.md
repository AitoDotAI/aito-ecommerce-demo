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

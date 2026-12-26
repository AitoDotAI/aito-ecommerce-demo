# M2, M3 and M1-c (prereg amendment 2): results

Run once on 2026-11-30, 07:30–07:54Z (CPO slot, heavy.sh 2000 MB), against amendment 2 (78be20d, 2a 77d44d8), judged by
`scripts/check_low_sellers.py` (762563b). Numbers in `low-sellers-results.json`.

Seeds: 42, 7, 99 and the three smallest seeds ≥ 9001 that generate on main: **9005, 9006, 9010** (9001–9004 and 9007–9009 stop in
the incident planner on main).

| id | value | bar | result |
|---|---|---|---|
| M23-0 | f692422 = M2/M3 off on seeds 42 and 7 (25 of 25 files); main = all off on 42 (24 of 24) | identical | **PASS** |
| M2-a | overpriced units, planted ÷ M2 off: 0.858 | ≤ 0.80 | **FAIL** |
| M2-b | min list price ÷ category median: 0.22 (60 SKU-seeds) | ≥ 1.30 for all | **FAIL** |
| M3-a | dead units, planted ÷ M3 off: 0.440 | ≤ 0.25 | **FAIL** |
| M3-b | dead units in offer months: 0.427 | ≤ 0.25 | **FAIL** |
| M1-c | misplaced ÷ controls, pooled, no floor: 0.992 (1,041 misplaced units on offer) | [0.9, 1.1] | PASS |

Not tuned or re-run after seeing this. What reading the code shows (diagnosis, no new run):

- **M2-b's bar was the wrong comparison.** The markup is applied exactly (planted ÷ M2-off list price equals each SKU's drawn
  markup, e.g. 1.399, 1.441). But a category median mixes pack sizes: a 1.5 kg and a 15 kg dry food are one category, so a
  marked-up small pack sits at 0.71× the median and a large one at 5×. The bar should have compared like with like (the SKU's own
  unmarked price, or its item type and pack size).
- **M2-a and M3 are weaker than their odds factors because the generator scales ODDS of already-likely purchases.** Buy-again
  purchases are `_scale_odds(INTENT_P[intent], odds)`: at a base chance of 0.9, odds × 0.15 still leaves about 0.57, so units fall
  far less than the factor. The checkout add-on (dental chews with dog dry food) does not read the odds at all. The bars assumed
  units scale like the factor; they do not. The effects are there (0.86 and 0.44), only smaller than pre-registered.
- **M1-c passes**: with no volume floor, misplaced promotions sell like full-price products (0.99), as planted. Together with
  27.11's M1-a failure (0.85 on the 27 product-months above the floor), the floor-gated subset was the unrepresentative one.

**The planted M2 and M3 effects are NOT verified.** The data is usable for the demo, but no pricing-finding claim may lean on
M2 or M3 until an amendment passes.

What a fix would need (not done, Antti's and the CPO's call): an amendment 3 that sets M2/M3's strength on the purchase
probability (or applies DEAD_ODDS also to the buy-again and checkout paths), a like-for-like M2-b, bars derived from that
mechanism, and fresh seeds.

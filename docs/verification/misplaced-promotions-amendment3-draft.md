# DRAFT, not adopted, not run: amendment 3 to misplaced-promotions-prereg.md (M2, M3)

Written 2026-11-30 after amendment 2's M2-a, M2-b, M3-a and M3-b failed (`low-sellers-data.md`). Those FAILs stand. Nothing here runs
before Antti picks an option and the CPO books a slot; once picked, this text moves into the prereg as amendment 3, frozen before
any generation.

## Why the bars failed (from the code)

- The odds factors act on `_scale_odds(base p, odds)`: a likely purchase (buy-again intent, base p about 0.9) loses far less than
  the factor, and the checkout add-on (dental chews with dog dry food) reads no odds at all.
- M2-b compared a SKU's list price with its category's median, which mixes pack sizes.

## The pick (Antti's)

**(i) Keep the mechanism (odds × markup^ε for M2, odds × 0.15 for M3) and set the bars to what it gives.**
The bars are derived on **calibration seeds** that are never judged (the three smallest seeds ≥ 12001 that generate on main):
the planted ÷ off unit ratio measured there is the mechanism's own effect, and the bar is set halfway between it and 1.0
(M2-a ≤ (1 + r2)/2, M3-a ≤ (1 + r3)/2, M3-b the same as M3-a). The judged seeds are then 42, 7, 99 and the three smallest
≥ 13001 that generate on main. A shop then sees weaker low sellers than "dead" suggests (about ×0.44 today).

**(ii) Change the mechanism so the planted strength is what a shop sees.**
M3: a dead product is never picked into a buy-again intent or a checkout add-on, and its showings convert at × 0.15 on the
probability (not the odds). M2: its purchase probability is × markup^ε on every path. Pre-registered bars then follow from the
mechanism directly: M2-a ≤ the units-weighted mean of markup^ε over the drawn M2 SKUs + 0.10; M3-a and M3-b ≤ 0.25. Same seeds
as (i), no calibration seeds needed. M23-0 (the switches off reproduce the bytes) is re-run because the generator changes.

**For both: M2-b like for like.** Each M2 SKU's planted list price ÷ the same SKU's list price in its M2-off generation (first
month) is within 0.01 of its drawn markup, for all of them, and ≥ 1.30.

## Recommendation

(ii). A dead product should look dead on the page that is meant to find it; (i) verifies a weaker effect than the one the demo
would describe.

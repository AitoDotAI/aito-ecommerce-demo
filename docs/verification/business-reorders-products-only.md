# Business reorders: the published figure, counted over products only

Run 29.12.2026. For ADR 0034's claim: buyers with 1–2 earlier orders, UCI Online Retail II, orders before 1 Sep 2011 as training.

**Result: Aito's top suggestion was in the buyer's next order for 28.6 % of them, against 15.48 % (98 of 633) for the strongest of five classical baselines (EASE), so the claim says 15 %.** With postage counted as a product it was 31.0 % against 15.4 %.

| Method | As published, of 636 buyers | Products only, of 633 | |
|---|---|---|---|
| Aito | 197 | 181 | 28.6 %, 95 % [25.1, 32.2] |
| EASE | 98 | 98 | 15.48 % [12.8, 18.5] |
| The buyer's own repeats | 92 | 88 | 13.9 % |
| Bought together | 79 | 79 | 12.5 % |
| Most bought | 53 | 53 | 8.4 % |
| Most bought in the last 2 months | 21 | 21 | 3.3 % |

Aito's lead over EASE is 13.1 percentage points, 95 % [9.0, 17.1], paired by buyer (5,000 resamples).

## How it was counted

- **A hit:** the top suggestion was in the buyer's first order on or after 1 Sep 2011. One order per buyer.
- **First check:** all six published counts had to come out exactly before anything was left out. They did.
- **What is left out:** the 14 codes in `src/uci_not_goods.py` (postage, fees, corrections, samples, test products). The list was fixed before the run.
- **Where:** in the finished suggestions, so the first real product counts as the top one, and in the next orders. The same for every method.
- **Three buyers drop out:** their next order holds nothing but such lines.
- **Why Aito's figure falls:** postage was its top suggestion for 27 buyers, and 26 of those counted as right. The first real product was right for 10 of the 27.

## What this doesn't show

- **Nothing was retrained or retuned** without the postage lines. They are still in the training data of every method.
- **Buyers with 3 or more orders, and all buyers together,** have not been rechecked without postage.
- The figure is for the top suggestion, not the whole order, and for one wholesaler.

## How to repeat it

- Aito: `./do uci-check` counts both, 197 of 636 and 181 of 633. The run behind this page used aito-core f154483ab3, the benchmark's own build.
- EASE, own repeats and most bought: `tests/test_backtest_uci_reproduction.py`, after `./do uci-prepare`.
- The other two: aito-core 625867faca, `benchmarks/ecommerce-reco/baselines.py`, `CoOccurrence(1, "sum")` and `Popularity(2)`.

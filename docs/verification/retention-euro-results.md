# Retention in euros: result of the judged run

**Q1 passes and Q2 passes** under the bars frozen on 23.12.2026 (`retention-euro-prereg.md`). By that file's section 5, the euro net and the "Best:" pick are ELIGIBLE to return to the Retention panel. They do not return without Antti's yes.

- **Run:** GitHub Actions 52130768331, 27.12.2026, main `37c9522`, `--set judged`, 4,500 customers per seed, public image v2.12.0. Run once.
- **Data:** generated PetNord data. The truth is the generator's, never Aito's.
- **Judged seeds:** 3102, 3106, 3107, the first three candidates, all accepted. 3107 generates only since #240, and its recalled product line is a topped-up one. Its result is in line with the other two.

## Q1: is Aito's pick worth more than the best single action for everyone?

Bar: the upper end of the 95 % interval of the difference is below 0 on all three seeds. **Pass.**

Mean regret is the euros per customer lost against the truth's best action; lower is better.

| seed | customers | Aito | best constant (Personalised ad) | difference [95 %] | agreement with the truth's best |
|---|---|---|---|---|---|
| 3102 | 4,499 | 1.27 | 4.31 | −3.05 [−3.23, −2.87] | 55.8 % |
| 3106 | 4,500 | 2.01 | 5.17 | −3.17 [−3.38, −2.96] | 50.9 % |
| 3107 | 4,499 | 1.55 | 4.71 | −3.17 [−3.39, −2.95] | 63.1 % |

Reported, not judged: always email 8.35 / 9.66 / 9.07; never act 9.53 / 11.06 / 10.48.

## Q2: is the order value right per spend band?

Bar: pooled relative error within ±0.10 in every band, with at least 100 pooled buying rows. **Pass.**

| band | pooled error | buying rows | per seed (3102, 3106, 3107) |
|---|---|---|---|
| low | +3.2 % | 434 | +3.0 %, +2.3 %, +4.0 % |
| mid | +0.8 % | 1,485 | +1.7 %, +2.2 %, −2.0 % |
| high | −0.1 % | 2,017 | +0.1 %, +0.1 %, −0.5 % |

## What this does not show

- **Not that the actions work in a real shop.** It shows that Aito recovers effects planted in generated data (prereg section 6).
- **Aito's "Best:" is the truth's best for only 51 to 63 % of customers.** The regret is small because the misses are mostly near-ties in euros; that reading is an inference from the two figures, not measured. Copy next to the pick must not call it certain.
- **Not the euro figure's own accuracy per customer.** The book judged the ranking and the order value per band, not the error of each customer's net euros.
- **One engine and one client:** v2.12.0, `/api/v2`. Another version needs its own run.

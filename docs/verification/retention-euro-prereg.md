# Retention in euros: does Aito recover the planted best action? (pre-registration)

**Status: FROZEN 23.12.2026 (Antti via CPO)**, decision 31 in the ai log (`log/2026-12-20-antti-blocked-items-decisions.md`, commit d056ca0): "freeze ecommerce #237 with option 2 at 4,500 customers (Q1 per seed, Q2 pooled per band, >=100 buyers)".

**What is frozen:**
- **Customers:** 4,500 per seed. The runner refuses the judged set at any other size (`JUDGED_CUSTOMERS`).
- **Q1:** per judged seed, the upper end of the 95 % interval of mean regret(Aito) − mean regret(best constant) is below 0, on all three.
- **Q2:** pooled per band over the three judged seeds, |pooled relative error| ≤ 0.10 on the point, with at least 100 pooled buying rows per band (5a, option 2).
- **Seeds:** the judged list and its admission rule are as in section 3.

Nothing below this line changes after a judged run.

Ticket td-20261123174836579935 (CPO review of aito-shopify #276, 23.11.2026). The Retention actions panel lost its euro "Adds over no action" and its "Best:" pick, because nothing checked them. Bringing them back needs all of:
1. this book;
2. its order-value half;
3. Antti's yes, because it is prediction semantics and a published number.

This file fixes the design before any judged number exists. An exploratory run was made on 2026-10-29 (`action-recovery.md`: one seed, 300 customers, Aito's top action was the generator's best for 81 %). It was not pre-registered, and its "truth" valued each action with Aito's own order-value estimate. This book removes both weaknesses.

## Amendment 1: the judged candidate list is extended (DRAFT, pending Antti's yes)

**Why.** The first judged run (main e56d184, Actions run 51269624660, 23.12.2026, 4,500 customers) stopped before any ranking. The generator refused 3 of the 5 judged candidates by one and the same assertion in `data/incidents.py`:
- 3107: "incident line dog/dry-food/None/('Salmon',) has 2 SKUs, need 3"
- 3108: the same, 2 SKUs
- 3109: the same, 1 SKU

Only 3102 and 3106 generated. The frozen rule makes too few admissible seeds a loud failure, so the run stopped.

**No judged number exists.** Seed admission runs before ranking, so no seed was scored: there is no Q1 or Q2 value for 3102 or 3106, and nobody has seen a judged outcome.

**The generator's limit.** Across every seed tried, **3 of 7** generate (3112, 3102, 3106 out of 3101, 3112, 3102, 3106, 3107, 3108, 3109). Every refusal is the same single assertion: the planted Salmon dry-food incident needs a line of at least 3 SKUs, and the seed's catalogue does not always draw one. Making the incident planner choose a line the catalogue can carry is a generator change of its own, tracked separately; it is not part of this book.

**The change.** The judged candidate list gets fresh seeds appended, in this order: **3114, 3117, 3118, 3119, 3120, 3122, 3123**. They were checked unused in both repositories on 23.12.2026; 3115, 3116 and 3121 occur elsewhere and were passed over. The rule is unchanged: the first three candidates the generator accepts, in order, with every refusal recorded. So 3102 and 3106 stay the first two judged seeds, and the third is the first admissible new one. At the observed 3-in-7 rate, P(at least one more admissible) ≈ 1 − (4/7)⁷ ≈ 98 %.

**Why this does not bias the result.** Admission depends only on the generated catalogue, before any ranking or estimate exists. Nothing else in the freeze changes: the bars, 4,500 customers, Q2 pooled, the engine, the truth.

**Status: DRAFT.** It becomes part of the frozen design only when Antti accepts it. Until this file says "Amendment 1: ACCEPTED", the extended list is not on main, and judged runs dispatch only from main.

## 1. Questions

- **Q1 (the ranking).** Ranking a customer's candidate actions by Aito's expected euros, exactly as Retention does (`src.retention_actions.ranked_actions_for`), picks an action. Is that pick worth more, by the generator's own truth, than the best single action a shop could apply to everyone?
- **Q2 (the order value).** Retention values an order by `_estimate spend_30d_eur` per spend band. Is that within a stated tolerance of the generator's true mean order value of the buyers in that band?

## 2. Truth (the generator's, never Aito's)

The truth comes from `data/customer_actions.py`; the book reads it through `scripts/retention_euro_lib.py`.
- **Purchase chance after an action.** `_lifts` (the planted A1 to A5) times `BASE_CHAIN` for the customer's recency, with 0.7 on the visit step for an open issue, each step capped at 0.95. This is exactly how `_row` draws it.
- **Order value per customer.** The generator's typical order (`_typical_order_eur`) × exp(σ²/2), with σ = 0.35: the mean of its drawn spend.
- **Net of an action.** p × value − (sent cost + p × the cost on an order).
- **Candidates.** The app's own (`candidates_for`): no ad without tracking consent.

## 3. Data, engine and seeds

- **Data.** The PetNord fixtures, `data/generate_fixtures.py` at the commit of the judged run, with `RNG_SEED` set per seed, the same way `scripts/planted_effects.py` does it. Only `customers`, `customer_actions` and `action_contexts` are loaded: about 3,000, 5,700 and 3,000 rows, under the free engine's cap.
- **Engine.** The public image `ghcr.io/aitohq/aito:v2.12.0` (the shared instance's version) as a GitHub Actions service container on the runner's loopback, auth off. It is read through the app's default client (`AITO_USE_V2` unset, so `/api/v2`, env `master`), with the schemas exactly as `src/schema.py` defines them and `src/data_loader.py` loads them, as the deployed demo reads them. Workflow: `.github/workflows/retention-euro-book.yml`. No laptop engine, no shared instance.
- **Population.** Every customer in `action_contexts`, not a sample.
- **Seeds: an ordered candidate list per set, fixed here.** The generator refuses some seeds by its own assertions. The development run found one: seed 3101 failed `data/incidents.py` with "incident line dog/dry-food/None/('Salmon',) has 2 SKUs, need 3". So each set takes the FIRST candidates, in this order, that the generator accepts, and records every refused seed with its reason (`admit_seeds`). Any other error stops the run, and too few admissible seeds is a failure, never a smaller sample.
  - **Development** (code check only, never judged): the first of **3101, 3112, 3113**.
  - **Judged:** the first three of **3102, 3106, 3107, 3108, 3109**.
  - None of these occur in either repository before this file (checked 23.12.2026). 3103, 3104, 3110 and 3111 were passed over because the numbers occur in a data file, a count, a results file and an image.

## 4. Measures

- **Q1.** For each customer, regret(policy) = the truth's best net − the truth's net of the policy's pick. The policies:
  - **Aito**: Retention's pick.
  - **Best constant**: the one action with the least mean regret, chosen in hindsight from the truth (a strong baseline; a customer who may not get it gets no action).
  - **Always email** and **never act**: reported, not judged.
  - The paired difference is mean regret(Aito) − mean regret(baseline) over the seed's customers, with a 95 % percentile bootstrap interval (10,000 resamples, customers resampled, seed 1).
- **Q2.** Per spend band (low, mid, high): the relative error (estimate − truth) / truth. The truth is the mean true order value over the band's `customer_actions` rows with `purchased_30d`.
- **Also reported, not judged:** agreement of Aito's pick with the truth's best per customer, Aito's pick counts, and run times.

## 5. Bars (PROPOSED, pending the freeze)

- **Q1 passes** when the upper end of the interval of mean regret(Aito) − mean regret(best constant) is **below 0 on all three judged seeds**.
- **Q2 passes** when |relative error| ≤ **0.10** for **every band on every judged seed**, and every one of those bands has at least **100 buying rows** (`MIN_BAND_BUYERS`, CPO review). A band below the minimum is reported as thin and makes Q2 **not judgeable** on that seed: that is not a pass. Each band's count is reported.
- **Euros on the panel (Antti's call):** the book can say yes only when Q1 and Q2 both pass. A pass makes the euro net and the "Best:" pick ELIGIBLE to return; it does not return them. A Q1 miss keeps the panel as it is (chances and points over no action). A Q2 miss alone means the euros may only be shown with the band's measured error.
- A miss is reported as a miss. The bars do not move after a judged run; a changed bar needs fresh seeds.

### 5a. For the freeze: the size of the low spend band (Antti chooses one)

The development seed had **120** buying rows in the low band, against a minimum of 100. Both options below are proposals. The expected counts scale that one seed's 120 by the number of customers, so they are estimates from a single seed, not a measured spread.

| option | customers per seed | expected low-band buyers | `customer_actions` rows (≈ 1.88 per customer; the free engine caps a collection at 10,000) | ranking time per seed (375 s at 3,000) | what it needs |
|---|---|---|---|---|---|
| **A. as today** | 3,000 | ≈ 120 | ≈ 5,650 | ≈ 6 min | nothing; but a judged seed may fall under 100 and make Q2 not judgeable on it |
| **B. more customers (CPO's recommendation)** | **4,500** | ≈ **180** | ≈ 8,500 | ≈ 9–10 min | a generator parameter for the customer count (today a fixed `3001` in `gen_customers`), defaulting to 3,000 so the demo's data stays byte-identical, set only by this book; a check that the name pool stays unique at 4,500 |

- **Why not 5,000:** about 9,400 `customer_actions` rows sits too close to the free engine's cap, which a seed's spread could cross.
- **Why not a lower minimum:** a ±10 % claim on fewer than 100 orders is the thin evidence the minimum exists to prevent (CPO).

**Measured (development set, seed 3112, Actions run 51261890987, 23.12.2026; a code check, not a verdict):**

| customers per seed | low / mid / high buying rows | order value relative error low / mid / high | Aito − best constant (€ regret) | agreement | ranking time |
|---|---|---|---|---|---|
| 3,000 (A) | **120** / 319 / 437 | +2.5 % / +1.3 % / +2.0 % | −3.52 [−3.80, −3.23] | 66.0 % | 387 s |
| 4,500 (B) | **146** / 477 / 717 | +1.1 % / −1.8 % / +2.9 % | −3.22 [−3.47, −2.98] | 66.2 % | 720 s |

- **B lifts the low band less than scaling said:** 146, not about 180. Low spenders buy less, so the band grows more slowly than the customers. B still leaves the low band within reach of the 100 minimum on a judged seed's spread.
- **There is no room to go further** under the free engine's cap. About 200 low-band buyers would need about 6,200 customers, which is about 11,600 `customer_actions` rows.
- So the choice for the freeze is between:
  - **B with the 100 minimum**, accepting that a seed may come out "not judgeable" on Q2;
  - **A or B with Q2 judged on the pooled buyers of the three judged seeds per band** (≈ 360 or ≈ 440 low-band rows), while Q1 stays per seed. This is a design change, so it must be decided before the freeze, not after a run.

  Antti's call. **Recommended (CPO and shopify-a): option 2 at 4,500.**
- **If option 2 is chosen, what Q2 then means:**
  - **One test per band, not three.** There is a single pooled number per band: Σ n·estimate / Σ n·truth − 1 over the three judged seeds, each seed weighted by its buying rows (`pooled_band_errors`). Q1 stays one test per seed.
  - **Judged on the pooled POINT, not an interval:** |pooled relative error| ≤ 0.10 for each band, with at least 100 pooled buying rows. The truth is each buyer's EXPECTED order value from the generator, not a noisy draw, so an interval would only reflect which customers happened to buy, not uncertainty in the truth.
  - **The per-seed errors are reported beside it.** A seed outside ±10 % is visible, though it does not by itself fail the pooled test.
- The 3,000 run reproduced the earlier development run exactly (deterministic). The 4,500 generation loaded under the engine's cap.

## 6. What this does not show

- The truth is the generator's, so the book checks that Aito RECOVERS planted effects. It says nothing about whether the actions work in a real shop, whose effects are unknown and whose log is not randomised in the same way.
- The log is half randomised by construction (`_action_weights`). A real shop that acts only by rule gives weaker evidence (`action-recovery.md`: 48 % agreement with the rules alone).
- One engine version, v2.12.0, through the app's default client. aito-shopify `docs/verification/v2-parity-diagnosis.md` found that v1 tables and v2 collections give different `_predict` estimates on the same data, so a pass here holds for this configuration.

## 7. Development run (a code check, not a verdict)

GitHub Actions run 51259911813, 23.12.2026, public image v2.12.0, `--set dev`:
- **Seed 3101** was skipped: the generator refused it ("incident line dog/dry-food/None/('Salmon',) has 2 SKUs, need 3").
- **Seed 3112** was admitted: 3,000 customers, all ranked in 375 s.

| policy | mean regret per customer (generator's truth, €) |
|---|---|
| Aito (Retention's pick) | 1.59 |
| best constant in hindsight (Personalised ad) | 5.11 |
| always email | 9.30 |
| never act | 10.60 |

- **Aito − best constant:** −3.52 [−3.80, −3.23].
- **Agreement** with the truth's best action per customer: 66 %.
- **Order value:** the estimate is within +1.3 % to +2.5 % of the truth in every band. The buying rows per band are high 437, mid 319 and **low 120**.

Read only as a check that the book runs. Two things matter for the freeze:
1. **The low band is near the minimum.** At 120 buyers against 100, a judged seed could fall under it and make Q2 not judgeable. That is a reason to settle the minimum now, not after.
2. **Agreement (66 %) is lower than the exploratory 81 %,** while the regret is still a third of the best single action's. The exploratory run valued actions with Aito's own estimate; this truth does not. Agreement is reported, not judged.

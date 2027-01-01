# Action recovery, rerun on the current data release: the rule, written before the run (1.1.2027)

Asked by the CPO, 31.12.2026. The website quotes `docs/verification/action-recovery.md` (release 3b, 29.10.2026, one seed): "Aito's top
action is the best one for 81 % of 300 customers; mean regret €0.45, €9.36 for always emailing, €10.72 for never acting."
That is one run on one generation, with no interval.

## The rule

- **Same probe, same rule:** `docs/verification/action_recovery_probe.py`, unchanged in what it measures: the first 300 of the
  `action_contexts` rows after `random.Random(1).shuffle`, Retention's own ranking (`ranked_actions_for`), the seven candidates, the
  generator's expected net as the truth (`data.customer_actions._lifts`, `BASE_CHAIN`), regret = the truth of the generator's best minus the
  truth of the chosen action. "Agrees" means the top action equals the generator's best.
- **Data:** the current data release, env `clean-20261228` (release 5/6 generated data, seed 42), on a local engine loaded from the
  committed generated data. Generated data only; nothing is written to shared servers. The engine build and the data release are recorded
  in the results.
- **Added, not changed:** a 95 % interval for the share (Wilson) and for each of the three mean regrets (percentile bootstrap over the 300
  customers, 2,000 resamples, seed 1). The probe gets only this addition.
- **One run.** No second seed, no tuning of the candidates, the contexts or the ranking before the figures are read. If the run fails
  (engine error), it is rerun unchanged and the failure is reported.

## What is decided beforehand

Amended 1.1.2027 (commit time in git), still before any run (CPO decision, before the number exists; the first version, commit 3432a48, said the new
figures replace the old ones).

- **The public figure is the frozen three-seed run**, not this rerun: `docs/verification/retention-euro-results.md` (prereg
  `retention-euro-prereg.md`, frozen 23.12.2026; seeds 3102, 3106, 3107, about 4,500 customers each): Aito's top action is the generator's
  best for 51 to 63 % of customers, and it loses €3.05 to €3.17 per customer less than the best single action. It stays the public figure
  **whatever this rerun gives**.
- **This rerun is not a public figure.** It has 300 customers of one seed, and it exists to explain the gap to the 81 % of 29.10.
  (`action-recovery.md`); it is reported as that, with its interval, in the results note.
- **The 81 % and its table stop being quoted.** `docs/verification/action-recovery.md` gets a line on top that points to the larger run, and
  the demo script carries the same figure (51 to 63 %). The 29.10. run stays in the report as history.
- **The euro net on Retention.** The larger run says the euro net and the "Best:" pick may return to the Retention panel only with
  Antti's yes. The page shows euros today; the results note says whether that yes was given and where, or that none was found.

## How the result is read

- The share and the regrets are about the generated data, in which five situations were planted and half the assignments are a randomised
  test. They are not how well actions work in a real shop. The text that quotes them says that.
- The interval covers the choice of 300 customers from that data (sampling). It does not cover the model's own error, a second generation
  of the data, or another seed.

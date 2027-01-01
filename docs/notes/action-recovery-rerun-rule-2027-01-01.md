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

**The new figures replace the old ones whatever they are**: higher, lower, or with an interval that includes 0.81. Anywhere the old figures
stand (`docs/verification/action-recovery.md`, the website text, the demo script) they are changed to the new ones, with the date, the
release and the interval, and the old run is kept in the report as history. If the new share is clearly lower, the text says so and
does not cite the old one as the result.

## How the result is read

- The share and the regrets are about the generated data, in which five situations were planted and half the assignments are a randomised
  test. They are not how well actions work in a real shop. The text that quotes them says that.
- The interval covers the choice of 300 customers from that data (sampling). It does not cover the model's own error, a second generation
  of the data, or another seed.

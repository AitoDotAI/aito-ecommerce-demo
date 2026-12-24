# Session script: the KPI dashboard with an Aito layer (DRAFT, about 6 minutes)

**Status:** draft, held with the BI stack (#244–#250) for Antti's OK; td-20261222084704024462. For a BI audience whose question is *what does
Aito add to the dashboard a shop already has?* The verdict behind it: `docs/notes/2026-12-24-bi-dashboard-verdict.md`. Numbers below are the
generated shop's on the local engine (24.12); the dry run re-reads each one, and the script says the number the page shows, never one from
here.

**The line to land:** a dashboard says *what* happened; Aito says *who* is behind it and *what to do*, and the page says which is which.

## Before the session

- **Start the app well ahead** (at least a minute before anyone opens the page): the start warms the churn scores and actions in the
  background (about 15 s on a quiet 4-CPU box), and reads in that window are slow (the first screen took 12 s once). Open `/kpis/` once
  yourself after the warm-up line `warm: kpi churn scores` has printed.
- Have three tabs: `/kpis/`, `/kpis/?kpi=churn`, `/kpis/?kpi=churn&segment=pets:dog`.
- **The expected-leavers line** (the churn forecast's "about N … expected to stop ordering") depends on Antti's decision (verdict, option a or
  b). Until it is made, do not read that number aloud as a forecast: say the likely count and the list (step 3).

## 1. The cards: the shop's own sums (45 seconds)

Open `/kpis/`. Five cards: revenue, margin, orders, average order, churn, each with a sparkline.

> "These are the numbers your dashboard already has. Each card says **Counted**: the shop's own sums, no model."

Point at the badge, not the number. Hover a sparkline: the month and value.

## 2. Why revenue moved: exact, and honestly not Aito (45 seconds)

The panel on the right, block 1, **Why it moved**: the latest month's change split by channel and pet household, "adds up to the change, to
the cent". Badge: **Arithmetic**.

> "Any BI tool with a breakdown does this. We show it because the page and the agent give the same answer from one module, not because it is
> Aito."

Blocks 2 and 4 for revenue say **Not available** with the reason: no recorded actions for revenue. Say it plainly:

> "We do not pretend. Aito needs recorded actions to say what to do about revenue; this shop records only actions for bringing customers back."

## 3. Churn: where Aito is real (2½ minutes)

Click the churn card (or the second tab).

- **Top drivers** (badge **Aito**): each with its rate against the shop's and n. On the generated shop the strongest is tenure 18 months or
  more (churn 60 % against 32 %, n 635). If asked why long-tenure customers churn more: it is the generated data's pattern, churn counts from
  the last order.
- **Next month**: *say the likely count*, "N customers are more likely to leave than not", not the expected-leavers number, unless Antti chose
  option (a); then read it with its backtest line.
- **Top actions**: "for the 20 likely leavers with the most spend at risk, a personalised ad is best for 10 of them, plus €128 over doing
  nothing" (read the page's numbers). Each customer is ranked on their own, against no action, net of the action's cost.

> "Your dashboard can't produce any of these three from a monthly table. Aito learns them from the shop's own rows, and every one carries its
> evidence and n."

## 4. One segment, one link (45 seconds)

Choose pets: dog (or the third tab). The URL carries it; paste it to show it opens the same view cold.

> "Same question, a narrower group, a different answer. For dog households no customer is more likely to leave than not, and the page says
> so instead of showing an empty table."

## 5. The agent asks the same API (30 seconds, only if the agent is set up)

The page and the agent tool read `/api/kpi/v1`, so the agent cannot say something the page does not. Don't demo a live agent here unless it
has been rehearsed the same day.

## Close (20 seconds)

> "Counted, arithmetic, Aito: the badges tell your customer which is which. Aito's part is the who and the what-to-do, and for this shop it is
> churn."

## Not claimed

Drivers or actions for revenue, margin, orders or the average order; what is unusual this month (held, aito-accounting-demo #143); any
number as an experiment's measurement.

## Quick recovery

- **A block says "Couldn't load"**: the other blocks still answer; reload once. If the churn panel is slow (over 5 s), the warm-up has not
  run: say "it's scoring 2,000 customers" and carry on with step 4.
- **Banner "Sandbox: not served"**: only in the verification server; the app does not show it.

## Dry run checklist

For each step: the number on the page, its badge, its time to ready. Record the engine build, the start time and the warm-up line, and any
wording a viewer would stumble on.

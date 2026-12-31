# Session script: the KPI dashboard with an Aito layer (DRAFT, about 6 minutes)

**Status:** draft, merged with the BI stack (#244–#250, Antti 24.12); td-20261222084704024462. The expected number of leavers stays off
screen (Antti 24.12, item 85 (b)). The centre of a one-hour session: a recap
before it, the audience's questions and the ask after it. Written for a BI audience whose question is *what does Aito add to the dashboard
a shop already has, and how much setup does it take?* The verdict behind it: `docs/notes/2026-12-24-bi-dashboard-verdict.md`. Dry-run
24.12 on the generated shop (`docs/verification/kpi-dashboard.md`, section "Session dry run"); read the page's numbers aloud, not the ones
here.

**The line to land:** a dashboard says *what* happened; Aito says *what to do this week*, and *who* it is for; the page says which is which.

## Before the session

- **The page is hidden when `PUBLIC_DEMO=1`** (404 for `/kpis/` and `/api/kpi/*`, 31.12.2026), and `./do dev` sets it: start the app for this session with `PUBLIC_DEMO=0`.
- **Start the app well ahead**, at least a few minutes before the room opens it. The start warms the churn scores and actions in the
  background (7.5–14 s measured); reads in the ~15 s after a start are slow. Open `/kpis/` once yourself after that.
- **Run the preflight** on the session laptop once the app is up (with the built export and the KPI API on 8612):
  `cd frontend && CHROME_PATH=<chrome> node scripts/kpi-session-dryrun.cjs > preflight.json`. It walks steps 1, 3 and 5 below in a real
  Chrome and exits 1 when a step takes more than 3 s (`KPI_BUDGET_S`; the warm-up has not finished: wait and run it again), when anything is
  requested from another host, on a consent prompt, a "Couldn't load", a console error, or an expected number of leavers on screen. It
  prints one PASS/FAIL line per check. On the fixture server 24.12: 11/11, cards 0.4 s.
- The fonts are served by the app itself (#251), so the room's network no longer holds the first screen. Still load the page once on it.
- Tabs: `/kpis/?kpi=churn`, `/kpis/`, `/kpis/?kpi=churn&segment=pets:dog`.
- **No expected-leavers number on screen.** The page shows only the count of customers more likely to leave than not; the expected number
  undercounted in its backtest, and Antti decided 24.12 to keep it off screen (item 85 (b)). Do not read one out.
- Generated data only. If the audience's own data is used later, it is with pseudonymised ids only and after data handling is agreed: never
  in this session.

## 1. What do I do this week? (1½ minutes)

Open the churn tab. Go straight to block 4, **Top actions** (badge **Aito**):

> "Twenty customers with the most spend at risk are likely to stop ordering. For ten of them a personalised ad is the best next step, worth
> about €128 over doing nothing; for six a €10 voucher; for three an apology with a €5 credit." (read the page's lines)

Then block 3, **Next month**: "55 of 2,034 active customers are more likely than not to stop ordering in the next three months" (the page's
numbers). That is who the actions are for.

> "Each customer is ranked on their own: every action against no action, net of its cost, from the actions this shop has recorded before. It
> is Aito's estimate from the shop's history, not an experiment."

## 2. Why: the drivers, briefly (45 seconds)

Block 2, **Top drivers**: each driver's churn rate against the shop's, with n. On the generated shop: tenure 18 months or more, 60 % against
32 % (n 635); under 6 months, 10 % (n 1,052). If asked why long-tenure customers churn more: it is the generated data's pattern, and churn
counts from the last order.

Do not go into model internals; if asked, "it is the shop's own rows, queried directly; nothing is trained separately".

## 3. How much definition does this need? (1½ minutes)

The visible answer, in three lines (say them; point at the badges):

1. **The shop's tables, loaded as they are**: customers, orders and their lines, a monthly row per customer, and the actions the shop has
   recorded with their outcome. No model is trained or tuned; Aito answers from these rows.
2. **Five KPI definitions** written once (revenue, margin, orders, average order, churn), and **two segment fields** (channel, pets). Churn
   is defined as no order in the three months after a customer's latest one.
3. **The page and the agent ask the same API** (`/api/kpi/v1`), so the definitions live in one place.

The "ready template" moment: open `/kpis/` (revenue). Same five cards, same four blocks, every block badged.

> "For another shop, this view is the same template: map its tables to these, and every block either answers or says why it can't."

Revenue's blocks 2 and 4 say **Not available**, with the reason (no actions recorded for revenue). Say it plainly: "Aito needs recorded
actions to say what to do; this shop records them only for bringing customers back."

## 4. What your dashboard already does (45 seconds)

Still on revenue. Block 1, **Why it moved** (badge **Counted**): the latest month's change split by channel and pet household, adding up to
the change to the cent. Block 3, **Next month** (badge **Arithmetic**): the same month a year earlier scaled by the trend, with a range.

> "Any BI tool does these two. We show them so the baseline is honest, and the badges say they are not Aito."

## 5. One segment, one link (45 seconds)

The dog tab (or choose pets: dog). The link opens the same view cold.

> "A narrower group, a different answer: no dog household is more likely to leave than not, and the page says so instead of an empty
> table." Drivers by segment say they are not built yet.

## Close (20 seconds)

> "Counted, arithmetic, Aito: the badges tell your customer which is which. Aito's part is what to do this week, and for whom."

Then the questions and the ask (the session lead's part, not this script).

## Not claimed

Drivers or actions for revenue, margin, orders or the average order; drivers by segment; what is unusual this month (held,
aito-accounting-demo #143); any number as an experiment's measurement; an expected number of leavers.

## Quick recovery

- **A block says "Couldn't load"**: the other blocks still answer; reload once.
- **The churn blocks take more than a few seconds**: the warm-up has not run (the app was just started). Say "it is scoring 2,000
  customers" and go to step 3 meanwhile.
- **The first screen is blank for seconds**: the app was just started (see the churn line above); it fills in.

# ADR 0065: KPI dashboard — a BI view with an Aito layer beside each number

**Status:** Proposed (2026-12-24). Held for Antti's OK with the API it reads (#244–#248); the plan is `docs/notes/2026-12-23-bi-dashboard-plan.md` (#241, approved by the CPO 23.12).
**Date:** 2026-12-24
**Deciders:** Antti
**Builds on:** ADR 0041 (Retention: likely leavers and their actions), ADR 0051 (actions against "no action"), ADR 0013 (churn prediction), ADR 0043 (the public deploy's read-only key)
**Ticket:** td-20261222084704024462

## Context

Two partners ask the same question: what does Aito add on top of a dashboard a shop already has? A BI dashboard shows revenue, margin,
orders, average order value and churn by month and segment. It does not say why a number moved, which customers or fields drive it, where it
is heading with what certainty, or what to do. The demo already answers parts of that on separate pages (Retention's churn drivers and
actions, the accounting demo's "why it moved" on /cfo). This view puts those answers beside the KPI they explain, and says of each what kind
of answer it is.

## Decision

A page, `/kpis/`, over the read-only API `/api/kpi/v1` (`src/kpi_routes.py` over `src/kpi_answers.py`; the same module answers
aito-agent-frame's MCP tool, so the page and the agent cannot disagree).

- **A grid of five KPI cards:** revenue, margin, orders, AOV, churn. Each shows its latest month, the change from the month before and from
  the same month a year earlier (when the data holds one), and a sparkline of the last 12 months.
- **A segment filter:** the whole shop, a channel (first source) or a pet household ("no declared pets" is a value). The filter is in the
  URL, so a shared link opens the same view.
- **Choosing a KPI opens its Aito panel,** in this order:
  1. **Why it moved:** the latest month's change, split to the cent by the segment fields the filter does not fix. Counted.
  2. **Top drivers:** churn's drivers (Aito `_relate`), with n and whether each clears the 20-row floor.
  3. **Next month:** the seasonal range for revenue, margin, orders and AOV, with P(above this month) and its basis ("9 of 9 replayed
     months"), labelled arithmetic; churn's expected leavers (Σp) with a range, labelled Aito.
  4. **Top actions:** for churn, which action is best for how many of the likely leavers, and what it adds over no action. Aito's estimate
     from recorded actions, not an experiment.
- **Every block carries a kind badge:** Counted, Arithmetic or Aito. A block the API cannot answer shows the API's own reason (`available:
  false`), never an empty box and never an invented number.
- **The page is not in the navigation yet.** Adding it to the demo path is its own decision (this repo's rule on demo-path changes).

## Aito usage

No new query pattern. The page calls only the API above, which reuses: `churn_drivers` (`_relate`), `churn_risk.score_active_customers`
(`_predict`), `retention_actions.ranked_actions_for` (`_predict`, `_estimate`). The counted and arithmetic answers read rows with `_search`.

## Acceptance criteria

- A user sees five KPI cards, each with its latest month, the change from the month before, and a sparkline.
- When a user picks a segment, every card and the open panel show that segment's numbers, and the URL carries the choice.
- When a user opens a KPI, the panel shows the four blocks in order, each with its kind badge.
- When the API answers `available: false` for a block, the block shows that reason in words.
- When the API fails (an engine or read error), the page shows the error and the route that failed, not a blank grid.
- A tie is never worded as a lead, and a probability is never shown without its basis.

## Demo impact

None until the page is added to the navigation and `docs/demo-script.md`, which waits for Antti's OK of the set.

## Out of scope

- Aito's "what is unusual this month" lift (waits for a month selector in the shared `aito_why` package; the panel says so).
- Drivers and actions for revenue, margin, orders and AOV (none recorded; the panel says so).
- Editing, exporting or scheduling. The view is read-only.

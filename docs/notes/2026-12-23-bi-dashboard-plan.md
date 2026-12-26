# BI dashboard with an Aito layer: plan (td-20261222084704024462)

For the Kaivo view (Wed 27.1 11:00; usable by Fri 22.1) and Tangently's February material. The question both partners ask: what does Aito add on top of a dashboard? Synthetic data only. Written 23.12.2026 by shopify-a for the CPO.

## 1. Where it lives, and the one decision to make first

- **Repository: aito-ecommerce-demo** (Python, FastAPI + Next). The data (ecommerce.aito.ai), the driver code to reuse (aito-accounting-demo `/cfo`: `src/cfo_report.py`, `src/spend_report.py`, `src/unusual_this_month.py`) and the agent tool (aito-agent-frame) are all Python. The JavaScript e-commerce core would need a second implementation of the drivers, which the brief rules out.
- **DECISION (CPO, maybe Antti): how the driver code is shared, not copied.**
  - **(a) Recommended:** extract the generic part of the `/cfo` drivers into one small Python package that aito-accounting-demo, aito-ecommerce-demo and aito-agent-frame all depend on, pinned by commit. The generic part is the exact euro decomposition of a change by field, and the `_relate` "unusual this month" lift with its `$on` month scope and the 20-row floor. Any of the three repos can host it, under a module like `aito_why/`, or it can get its own small repository. A new repository is an org action.
  - **(b)** The accounting lane exposes the same functions from its own repo, and the other two import that repo by git URL.
  - Either way, the accounting lane owns the code, and I'll ask that session for the module before writing anything that touches it.

## 2. What it reuses, and what is new

| piece | reuses (aito-ecommerce-demo unless noted) | new |
|---|---|---|
| KPI series by month and segment | `overview_service.shop_totals` (orders, revenue), product margins (`product_kpi`), retention's churn definition (`retention_service`) | one `kpi_series(kpi, segment)` over them; **AOV** = revenue ÷ orders |
| **Why it moved** (latest month against the one before) | the `/cfo` drivers (§1): exact euros by field, plus Aito `_relate` "unusual this month" with the `$on` month scope | the e-commerce fields to split by: channel (first source), pet household, category, new vs returning |
| **Top 3 drivers**, filterable by segment | `churn_drivers.py` for churn; the `/cfo` `_relate` lift for revenue and margin | a ranked top 3 per KPI and segment, with the 20-row floor |
| **Forecast with probability** | `demand_forecast` (revenue), retention's `risk_summary` (expected leavers = Σp from `_predict`) | revenue and margin: a seasonal-naive RANGE labelled "arithmetic, from your own history", as /cfo does. Churn: Aito's Σp with its interval. The probability shown is P(next month is above this month), from that same range or Σp, never an unlabelled number |
| **Top 3 recommended actions** | `retention_actions` (churn: chances and points over no action; the euro figure waits for the Retention book, #237/#239) | revenue and margin: only actions with a measured effect. Where none exists, the panel says "no action measured yet" rather than inventing one |
| **Agent tool (MCP)** | aito-agent-frame builds it (§4) | one Python module, `src/kpi_answers.py`, behind both the API route and the tool |

## 3. The first screen

- **A KPI grid:** Revenue, Margin, Orders · AOV, Churn. Each card shows the latest month, its change against the month before (and the same month a year earlier), and a 12-month sparkline.
- **A segment filter** across the top: all, channel, pet household.
- **Clicking a KPI** opens the Aito panel beside it, top to bottom:
  1. **Why it moved:** the euro split, plus a column for what is unusual this month, never merged, as on /cfo.
  2. **Top 3 drivers.**
  3. **Next month:** the range and the probability, labelled by kind.
  4. **Top 3 actions.**
- **Every block says what kind of answer it is:** counted, arithmetic, or an Aito prediction. A tie is a tie.

## 4. The interface (for aito-agent-frame)

`src/kpi_answers.py`: pure functions over an Aito client, each returning a dataclass that serialises to JSON. The API route and the MCP tool both call them. Arguments are checked against fixed choices.
- `kpis()`: the KPI list (`revenue`, `margin`, `orders`, `aov`, `churn`) and the segment fields with their values.
- `kpi_series(kpi, segment=None)`: monthly values.
- `why_moved(kpi, month=None, segment=None)`: euro drivers (exact, summing to the change) and the unusual-this-month lifts (with n, or "too few rows to say").
- `drivers(kpi, segment=None, top=3)`.
- `forecast(kpi, segment=None)`: the range, the probability, and its kind (arithmetic or Aito, with the evidence).
- `actions(kpi, segment=None, top=3)`: the actions with their chances and their kind, or a stated "none measured".

**Data source:** the demo's own Aito environment, read-only (the public deploy's read-only key, ADR 0043). Development runs on generated fixtures and public-image engines in Actions. Nothing touches shared until a deploy, which is Antti's.

## 5. Order of work (each a reviewed PR, fail-first)

1. **The driver package,** per §1's decision, with the accounting lane.
2. **`kpi_answers.py`:** `kpis`, `kpi_series` and `why_moved` first, with tests on fixtures and the euro split's exactness asserted.
3. **The first screen:** the grid and the "why it moved" panel. It needs a verification report (this repo's gate, a UI flow).
4. **Drivers, forecast and actions,** each with its honesty label and a test that a tie is never worded as a lead.
5. **The interface handed to aito-agent-frame,** plus screenshots and the BI-fit verdict (what works, what feels forced) for Kaivo and Tangently.

**Target:** steps 1–3 before the holidays end, the rest by 15.1, a buffer to Fri 22.1.

# BI dashboard with an Aito layer: does it fit? (DRAFT, 24.12.2026)

**Status:** draft for Antti, td-20261222084704024462. Written by shopify-a from what is built (#244–#249) and measured on the generated shop
(`docs/verification/kpi-dashboard.md`). The question the two partners asked: **what does Aito add on top of a dashboard a shop already has?**

**Engine caveat:** the Aito answers below were measured on the local source-built engine `2.12.2-dev+095f0b600935`. **A recheck on v2.14.1 is
pending** (a container start that waits for Antti). The backtest is proven to give bit-identical answers on a 10k-row subset that fits the
free image, so the recheck is a ten-minute job once allowed.

## The short answer

Aito adds most where a dashboard stops: **who** is behind a number and **what to do** about it. It adds least where BI tools are already
good: the number itself, its trend, and an arithmetic split of a change. An honest demo leads with the first and does not pretend the second
is Aito.

## What works

- **Every block says what kind of answer it is** (Counted, Arithmetic, Aito). This is the demo's strongest point for a BI audience: it
  separates "the shop's own sums" from "a prediction", and it never fills a gap. Revenue's drivers and actions say plainly that none are
  measured, and the agent tool passes those gaps on as answers, not errors.
- **Churn is the KPI where the Aito layer is real end to end:** drivers from `_relate` with n (tenure 18 months or more: 60 % churn against
  32 %, n 635), a forecast from each customer's own `_predict`, and actions ranked per customer against "no action" net of their cost (a
  personalised ad best for 10 of the 20 most valuable likely leavers, +€128 over doing nothing). A dashboard cannot produce any of these from
  a monthly table.
- **Why it moved is exact** (to the cent, by channel and pet household) and adds up to the KPI's own change. Useful, but it is arithmetic:
  any BI tool with a breakdown does it. It earns its place as the shared answer for the page and the agent, not as an Aito feature.
- **One module answers the page and the agent** (`/api/kpi/v1`), versioned, so the agent cannot say something the page does not.

## What feels forced, or is not ready

1. **The churn forecast's Σp undercounts** (measured on 2.12.2-dev; recheck on v2.14.1 pending). In held-out months the actual number of
   customers who went three months without an order was 1.07×, 1.16× and 1.36× the sum of Aito's probabilities, above its 95 % range in the
   two latest. Churn rose month by month, and the score learns from calmer earlier months. "About 107 of 2,034 expected to leave (90–124)" is
   therefore likely low, and the range too narrow. The same scores feed Retention's "likely to leave" count.
2. **Four of five KPIs have only the arithmetic layer.** Revenue, margin, orders and the average order show their split and a seasonal range,
   but no Aito drivers or actions, because the shop has recorded actions only for bringing customers back. Shown to a BI audience, this
   reads as "Aito is a churn tool" unless the demo says why.
3. **"What is unusual this month"** (Aito's `_relate` lift, the /cfo idea) is not on: on this shop's month field the shared package's range
   would silently read the next month. The fix is built and held (aito-accounting-demo #143).
4. **The churn panel takes 5–12 s from a cold load,** because the forecast and the actions each score all 2,034 active customers. A partner
   will feel it. Ticketed with a plan to score once per data release (td-20261224134954634400).
5. **A driver can read oddly:** long-tenure customers churning more is the generated data's pattern, and the block words it correctly, but
   a viewer will ask. Say it is synthetic, or explain the definition (churn counts from the last order).

## Recommendation (holds whichever way the v2.14.1 recheck comes out)

- **Show churn as the Aito story, and the other four KPIs as the honest baseline,** with the kind badges doing the explaining.
- **For the expected leavers (Σp), choose one:**
  - **(a) show it beside its own backtest:** "In past months, the actual number was 1.07–1.36 times this estimate", with the range widened or
    labelled as too narrow; or
  - **(b) hold Σp back** and show only the count of customers more likely to leave than not, plus the per-customer list (Retention).
  If the v2.14.1 recheck shows the shortfall gone, (a) becomes a plain "checked: within range" line; if not, the recommendation is (b) until
  the score learns the trend. Either way, no unexplained "about 107".
- **Before a partner sees it:** the panel-time fix, the month-field lift (#143), and the page in the navigation (a demo-path decision).
- **Not claimed:** drivers or actions for revenue, margin, orders or the average order. Those need recorded actions of that kind, which
  the shop does not have.

// Run: node --test frontend/tests/   (./do frontend-test). The KPI dashboard's wording (ADR 0065) is built in lib/kpi.ts so it is tested
// without a browser: what a card says about a change, and that a probability never appears without its basis.
import assert from "node:assert/strict";
import test from "node:test";

import { cardFacts, changeText, churnForecastText, formatKpi, probabilityText, segmentParam, parseSegment, type ChurnForecast } from "../lib/kpi.ts";

const POINTS = [
  { month: "2025-04", value: 90000 }, { month: "2025-05", value: 95000 },
  ...["06", "07", "08", "09", "10", "11", "12"].map((m) => ({ month: `2025-${m}`, value: 100000 })),
  { month: "2026-01", value: 100000 }, { month: "2026-02", value: 100000 },
  { month: "2026-03", value: 112000 }, { month: "2026-04", value: 107094.09 },
];

test("a card states its latest month, the change from the month before and from a year earlier, and the last 12 months", () => {
  const f = cardFacts(POINTS);
  assert.equal(f.latest?.month, "2026-04");
  assert.equal(f.previous?.month, "2026-03");
  assert.equal(f.yearAgo?.month, "2025-04");
  assert.equal(f.last12.length, 12);
  assert.equal(f.last12[0].month, "2025-05");
});

test("a month missing from the series is not taken as the month before", () => {
  const f = cardFacts([{ month: "2026-01", value: 5 }, { month: "2026-03", value: 7 }]);
  assert.equal(f.previous, null);
  assert.equal(f.yearAgo, null);
});

test("values are worded per KPI", () => {
  assert.equal(formatKpi("revenue", 107094.09), "€107,094");
  assert.equal(formatKpi("aov", 74.981), "€74.98");
  assert.equal(formatKpi("orders", 1430), "1,430");
  assert.equal(formatKpi("churn", 0.3127), "31.3 %");
});

test("a change is worded with its sign, and churn's in percentage points", () => {
  assert.equal(changeText("revenue", 107094.09, 112000), "−€4,906 (−4.4 %)");
  assert.equal(changeText("orders", 1430, 1400), "+30 (+2.1 %)");
  assert.equal(changeText("churn", 0.30, 0.28), "+2.0 points");
  assert.equal(changeText("revenue", 5, 5), "no change");
});

test("a probability is never shown without its basis", () => {
  assert.equal(probabilityText(1, "9 of 9 replayed months"), "9 of 9 replayed months were above this month (P = 1.00, from few months: not a certainty)");
  assert.equal(probabilityText(0.667, "6 of 9 replayed months"), "6 of 9 replayed months were above this month (P = 0.67)");
  assert.equal(probabilityText(0.5, undefined), null);
  assert.equal(probabilityText(null, "0 of 0 replayed months"), null);
});

test("a segment travels as field:value and back", () => {
  assert.equal(segmentParam({ field: "pets", value: "no declared pets" }), "pets:no declared pets");
  assert.deepEqual(parseSegment("channel:paid_search"), { field: "channel", value: "paid_search" });
  assert.equal(parseSegment(""), null);
  assert.equal(parseSegment("nonsense"), null);
});

// The expected leavers (Σp) undercounted 1.07-1.36× in the held-out backtest; showing it is Antti's call (verdict option a). Until then the
// page says only the count more likely to leave than not (option b), and no Σp or its interval is on screen.
test("the churn forecast sentence shows the likely count and not the expected leavers", () => {
  const f = { available: true, kind: "aito", horizon: "the next three months", active_customers: 2034, expected_to_leave: 107.1, likely_to_leave: 55,
              interval: [90.3, 124.0], interval_note: "a 95 % range if customers leave independently of each other", risk_deciles: [], n: 2034, enough: true,
              evidence: "x" } as const;
  const text = churnForecastText(f as unknown as ChurnForecast);
  assert.match(text, /55 of 2,034 active customers are more likely than not to stop ordering in the next three months/);
  assert.doesNotMatch(text, /107|90|124|expected/);
});

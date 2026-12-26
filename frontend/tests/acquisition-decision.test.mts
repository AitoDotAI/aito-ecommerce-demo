// docs/notes/decision-per-screen-proposals.md (a): Acquisition ends in a decision, which source to grow, ranked by the customers who STAY
// (3 or more orders in their first 6 months: the page's "Becomes regular"). No spend data exists, so no ROI or spend claim; a lead is stated only
// when the top source's interval is clear of the next one's.
import { test } from "node:test";
import assert from "node:assert/strict";
import { acquisitionDecision } from "../lib/acquisition-decision.ts";

const decide = (...args: Parameters<typeof acquisitionDecision>) => { const d = acquisitionDecision(...args); assert.ok(d, "a decision"); return d; };

const src = (source: string, conv: [number, number, number, number], reg: [number, number, number, number]) => ({
  source, sessions: conv[1], conversion: { successes: conv[0], total: conv[1], low: conv[2], high: conv[3] },
  labelled_customers: reg[1], regular: { successes: reg[0], total: reg[1], low: reg[2], high: reg[3] }, predicted_regular: 0, source_lift: 1, landing: [] });
const organic = src("organic", [300, 10000, 0.027, 0.034], [84, 400, 0.17, 0.25]);
const paid = src("paid_search", [400, 10000, 0.036, 0.044], [36, 400, 0.066, 0.12]);
const email = src("email", [50, 2000, 0.019, 0.033], [20, 100, 0.13, 0.29]);

test("a clear lead: the source whose customers stay names itself, with its share, interval and n; a better converter is contrasted", () => {
  const d = decide([paid, organic]);
  assert.match(d.decision, /^organic brings the customers who stay$/);
  assert.match(d.impact, /21 % of its customers stayed \(3 or more orders in their first 6 months; 95 % interval 17–25 %, 400 customers\)/);
  assert.match(d.impact, /paid_search converts the most new visitors \(4 %\), but 9 % of its customers stayed/);
  assert.match(d.ranking, /^Ranked by customers who stay: organic · paid_search$/);
});

test("overlapping intervals: no lead is claimed", () => {
  const d = decide([organic, email, paid]);
  assert.match(d.decision, /^No source clearly keeps more of its customers$/);
  assert.match(d.impact, /organic and email keep about as many/);
  assert.match(d.ranking, /organic · email · paid_search/);
});

test("never a spend, ROI or euro claim", () => {
  for (const d of [decide([paid, organic]), decide([organic, email])]) assert.doesNotMatch(`${d.decision} ${d.impact} ${d.ranking}`, /ROI|spend|budget|€|return/i);
});

test("the page's labels name the sources", () => {
  const d = decide([paid, organic], (s) => ({ organic: "Organic search", paid_search: "Paid search" } as Record<string, string>)[s]);
  assert.match(d.decision, /^Organic search brings/); assert.match(d.ranking, /Organic search · Paid search/);
});

test("sources with no labelled customers are left out; fewer than two leaves no ranking claim", () => {
  const none = src("affiliate", [10, 500, 0.01, 0.04], [0, 0, 0, 0]);
  assert.doesNotMatch(decide([organic, paid, none]).ranking, /affiliate/);
  assert.equal(acquisitionDecision([organic, none]), null);
});

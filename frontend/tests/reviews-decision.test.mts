// docs/notes/decision-per-screen-proposals.md (a): Reviews ends in a decision, which bad experiences to answer first. The card says only what the
// page's own numbers say: replying is recommended only when the reply effect's interval says fewer leave; a tie recommends nothing.
import { test } from "node:test";
import assert from "node:assert/strict";
import { reviewsDecision } from "../lib/reviews-decision.ts";

const reply = (verdict: "fewer leave" | "more leave" | "a tie", ratio = 0.62, lo = 0.45, hi = 0.85) =>
  ({ replied_months: 400, replied_churned: 40, unreplied_months: 600, unreplied_churned: 97, risk_ratio: ratio, interval_low: lo, interval_high: hi, verdict });
const negative = { field: "had_negative_review", value: "true", lift: 2.1, interval_low: 1.6, interval_high: 2.8, rows_with_value: 300, condition_rows: 2000 };

test("fewer leave after a reply: reply first, with the reply effect's numbers and a link to Review triage", () => {
  const d = reviewsDecision([negative], reply("fewer leave"));
  assert.equal(d.kind, "act");
  assert.match(d.decision, /^Reply to negative reviews first/);
  assert.match(d.impact, /10 % .* 16 %/);                       // 40/400 replied vs 97/600 unreplied, the page's own counts
  assert.match(d.impact, /×0\.62 \(95 % interval 0\.45–0\.85\)/);
  assert.match(d.impact, /wrote a negative review leave 2\.1× as often \(1\.6–2\.8\)/);
  assert.equal(d.href, "/review-triage/");
});

test("a tie recommends nothing and says why", () => {
  const d = reviewsDecision([negative], reply("a tie", 0.9, 0.6, 1.3));
  assert.equal(d.kind, "none");
  assert.match(d.decision, /No reply rule yet/);
  assert.match(d.impact, /doesn't show whether replying changes who leaves/);
  assert.equal(d.href, null);
});

test("more leave after a reply is stated plainly, with no instruction to reply", () => {
  const d = reviewsDecision([], reply("more leave", 1.4, 1.1, 1.8));
  assert.equal(d.kind, "warn");
  assert.doesNotMatch(d.decision, /Reply to negative reviews first/);
  assert.match(d.impact, /more customers leave/);
});

test("without the negative-review row (its lift is not clear) the card leaves that sentence out", () => {
  assert.doesNotMatch(reviewsDecision([], reply("fewer leave")).impact, /wrote a negative review leave/);
});

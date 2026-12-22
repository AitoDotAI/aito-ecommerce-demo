// docs/notes/decision-per-screen-proposals.md, the (b) moves (structural, built ahead of Antti's pick of the (a) cards; CPO 22.12):
// owner views that end in a decision stay under "Run the shop"; exploring, evidence and developer pages sit apart; the shopper side says what it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { NAV } from "../lib/nav.ts";

const group = (label: string) => NAV.flatMap((h) => h.groups).find((g) => g.label === label);
const hrefs = (label: string) => (group(label)?.items ?? []).map((i) => i.href);

test("the shopper side is labelled as the storefront", () => {
  assert.deepEqual(hrefs("The storefront"), ["/shop"]);
});

test("Analytics is under Explore, not among the owner's decision views", () => {
  assert.deepEqual(hrefs("Explore"), ["/customers"]);
  assert.ok(!hrefs("Run the shop").includes("/customers"));
});

test("evidence is 'How we know', developer pages 'How it works', and the old search measurement says so", () => {
  const how = NAV.find((h) => h.label === "How we know");
  assert.ok(how, "a 'How we know' heading");
  assert.deepEqual(hrefs("How it works"), ["/query-patterns"]);
  const search = how!.groups.flatMap((g) => g.items).find((i) => i.href === "/evidence/personalised-search");
  assert.match(search!.label, /earlier/i);
});

test("the prototype feedback-patterns page is not linked", () => {
  const src = readFileSync(new URL("../components/customers/SegmentFeedbackPatterns.tsx", import.meta.url), "utf8");
  assert.doesNotMatch(src, /href="\/feedback-patterns\//);
});

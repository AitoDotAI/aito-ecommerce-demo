// Run: node --test frontend/tests/   (./do frontend-test). Lifts as text, tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";
import { barReach, barShare, liftSize, liftText, shownChain } from "../lib/lift-text.ts";

test("a small lift keeps two significant digits; every other lift is as before", () => {
  assert.deepEqual([0.0052, 0.0004, 0.00000012].map((l) => liftText(l, 1)), ["0.0052", "0.00040", "0.00000012"]);
  assert.deepEqual([0, 0.05, 0.31, 1.3, 7.97].map((l) => liftText(l, 1)), ["0.0", "0.1", "0.3", "1.3", "8.0"]);
  assert.equal(liftText(0.05, 2), "0.05");
});

test("the shown factors multiply to the shown result, with a small lift among them", () => {
  const base = 0.34, final = 0.012;
  const { lifts, normalizer } = shownChain(base, [0.0052, 2.1, 1.6], final);
  assert.deepEqual(lifts, ["0.0052", "2.1", "1.6"]);
  assert.ok(Math.abs(lifts.reduce((p, l) => p * Number(l), base) * normalizer - final) < 1e-9);
});

test("a lift of 0 needs no constant and is not an error", () => {
  assert.deepEqual(shownChain(0.34, [0, 2], 0), { lifts: ["0.0", "2.0"], normalizer: 1 });
});

test("lifts order by how far they move the odds, with 0 first", () => {
  assert.deepEqual([1.1, 0, 2.5, 0.0052, 0, 0.5].sort((a, b) => liftSize(b) - liftSize(a)), [0, 0, 0.0052, 2.5, 0.5, 1.1]);
});

test("a lift of 0 fills its bar and does not flatten the others", () => {
  assert.equal(barReach([1e-7, 2, 0.5]), 2);   // as good as 0: it would press a ×2 bar down to 4 %
  const reach = barReach([0, 2, 0.5]);
  assert.equal(reach, 2);
  assert.deepEqual([0, 2, 0.5, 1].map((l) => barShare(l, reach)), [1, 1, 1, 0]);
});

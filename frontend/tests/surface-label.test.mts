// Run: node --test frontend/tests/   (./do frontend-test). The Product view's surface names, tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";
import { surfaceLabel } from "../lib/surface-label.ts";

test("FAIL FIRST: the never-buy visitors' surface is named for what it is, not 'landing' (its 0 % is by construction)", () => {
  assert.equal(surfaceLabel("landing"), "never-buy visitors (bounces)");
});

test("every other surface is its name in words", () => {
  assert.equal(surfaceLabel("bought_together"), "bought together");
  assert.equal(surfaceLabel("for_you"), "for you");
  assert.equal(surfaceLabel("search"), "search");
});

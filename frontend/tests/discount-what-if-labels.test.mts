// Run: node --test frontend/tests/   (./do frontend-test). The discount what-if's visitor-facing words, tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";
import { DISCOUNT_WHAT_IF_SUBTITLE, inTheData, isUnobserved, normaliserLabel } from "../lib/discount-what-if-labels.ts";

const INTERNAL = /`|_predict|normaliser|\$why/;

test("FAIL FIRST: the subtitle is in merchant words, with no query syntax", () => {
  assert.doesNotMatch(DISCOUNT_WHAT_IF_SUBTITLE, INTERNAL);
});

test("FAIL FIRST: a band the product was never shown at is labelled an estimate with no observed data", () => {
  const row = { shown: 0, purchased: 0 };
  assert.equal(isUnobserved(row), true);
  assert.equal(inTheData(row), "estimate only: never shown at this band");
});

test("a band with showings states its own counts and is not an estimate-only row", () => {
  const row = { shown: 38, purchased: 1 };
  assert.equal(isUnobserved(row), false);
  assert.equal(inTheData(row), "1 bought of 38 shown");
});

test("FAIL FIRST: the chain's normaliser factor is named in merchant words", () => {
  assert.doesNotMatch(normaliserLabel(0.995), INTERNAL);
  assert.equal(normaliserLabel(0.995), "0.995 (overall adjustment)");
  assert.equal(normaliserLabel(0.0004), "0.00040 (overall adjustment)");
});

test("impossible counts are logged and said, never shown as data, and do not throw (the Product view stays up)", (t) => {
  const logged = t.mock.method(console, "error", () => {});
  for (const row of [{ shown: -1, purchased: 0 }, { shown: 3, purchased: 4 }, { shown: 1.5, purchased: 0 }]) {
    assert.equal(inTheData(row), "counts unavailable");
    assert.equal(isUnobserved(row), false);
  }
  assert.equal(logged.mock.callCount(), 3);
});

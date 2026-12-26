// Run: node --test frontend/tests/   (./do frontend-test). A KPI factor's words, tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";
import { factorText } from "../lib/kpi-factor-text.ts";

test("properties read as before: a label and a value", () => {
  assert.equal(factorText({ fields: ["category"], values: ["dental-treats"] }), "Category: dental treats");
  assert.equal(factorText({ fields: ["discount_band", "rating_band"], values: ["10-15", "4"] }), "Offer: 10–15 % off · Stars: 4 stars");
  assert.equal(factorText({ fields: ["rival_launched"], values: [false] }), "Rival launched: no");
  assert.equal(factorText({ fields: ["list_price_index"], values: ["1.1"] }), "List price: 110 % of the first list price");
});

test("a sentence is printed as it is, with its hyphens", () => {
  const said = "product_state.discount_band is not 10-15, although product_state.stock is low";
  assert.equal(factorText({ fields: ["condition"], values: [said] }), said);
  assert.equal(factorText({ fields: ["age", "condition"], values: ["new", said] }), `Age: new · ${said}`);
});

test("a number or an empty value is text, not an error", () => {
  assert.equal(factorText({ fields: ["image_count"], values: [3] }), "Pictures: 3");
  assert.equal(factorText({ fields: ["stock"], values: [null] }), "Stock: null");
});

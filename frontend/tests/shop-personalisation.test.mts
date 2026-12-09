// Run: node --test frontend/tests/   (./do frontend-test). How "Picked for you" is personalised is decided in lib/shop-personalisation.ts so the default is tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";

import { parsePersonalisation, personalisationQuery } from "../lib/shop-personalisation.ts";

test("with no personalise parameter the Shop keeps the household's pets filter", () => {
  // Without it a dog household was shown an aquarium filter pad (identity + trust drops the pets filter, src/shop_grid.py).
  assert.equal(parsePersonalisation(""), "history-pets");
  assert.equal(personalisationQuery(parsePersonalisation("")), "&identity=1");
});

test("an unknown personalise value falls back to the default, history with the pets filter", () => {
  assert.equal(parsePersonalisation("nonsense"), "history-pets");
});

test("each choice maps to the query the API reads: trust only without the pets filter", () => {
  assert.equal(personalisationQuery("history"), "&identity=1&trust=1");
  assert.equal(personalisationQuery("history-pets"), "&identity=1");
  assert.equal(personalisationQuery("pets"), "");
});

test("the URL holds only what differs from the default", () => {
  assert.equal(parsePersonalisation("history"), "history");
  assert.equal(parsePersonalisation("pets"), "pets");
});

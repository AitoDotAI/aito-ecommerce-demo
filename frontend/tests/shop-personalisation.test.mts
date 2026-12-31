// Run: node --test frontend/tests/   (./do frontend-test). How "Picked for you" is personalised is decided in lib/shop-personalisation.ts so the default is tested without a browser.
import assert from "node:assert/strict";
import test from "node:test";

import { parsePersonalisation, personalisationQuery } from "../lib/shop-personalisation.ts";

test("with no personalise parameter the Shop asks without the customer's identity", () => {
  // With the customer in the query `_recommend` gave 60 %+ figures that were bought 15 % of the time, and ranked below the
  // product's plain purchase rate (held-out check, docs/notes/recommend-calibration-results-2026-12-30.md; engine tickets
  // td-20261014203906606327 and td-20261025121311386579). Pets and month alone agreed with `_predict`.
  assert.equal(parsePersonalisation(""), "pets");
  assert.equal(personalisationQuery(parsePersonalisation("")), "");
});

test("an unknown personalise value falls back to the default, the household's pets only", () => {
  assert.equal(parsePersonalisation("nonsense"), "pets");
});

test("each choice maps to the query the API reads: trust only without the pets filter", () => {
  assert.equal(personalisationQuery("history"), "&identity=1&trust=1");
  assert.equal(personalisationQuery("history-pets"), "&identity=1");
  assert.equal(personalisationQuery("pets"), "");
});

test("the URL holds only what differs from the default", () => {
  assert.equal(parsePersonalisation("history"), "history");
  assert.equal(parsePersonalisation("history-pets"), "history-pets");
});

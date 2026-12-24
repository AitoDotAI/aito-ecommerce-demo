// Run: node --test frontend/tests/   (./do frontend-test). Found by the KPI dashboard's verification (ADR 0065): an error answered as
// {"error": {"code", "message"}} (the KPI API) was shown as "[object Object]".
import assert from "node:assert/strict";
import test from "node:test";

import { serverErrorMessage } from "../lib/api-error.ts";

test("a plain error message is shown as it is", () => {
  assert.equal(serverErrorMessage({ error: "No product SKU-X in the catalogue" }), "No product SKU-X in the catalogue");
});

test("an error with a code and a message shows the message, not [object Object]", () => {
  assert.equal(serverErrorMessage({ error: { code: "engine", message: "the data could not be read (AitoError, status 503)" } }),
               "the data could not be read (AitoError, status 503)");
});

test("an error object without a message is shown as its JSON, never dropped", () => {
  assert.equal(serverErrorMessage({ error: { code: "x" } }), '{"code":"x"}');
});

test("a body without an error has no message", () => {
  assert.equal(serverErrorMessage({ detail: "x" }), null);
  assert.equal(serverErrorMessage(null), null);
});

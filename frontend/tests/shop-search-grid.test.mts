// td-20261227142632345041: the grid is hidden while a search shows, so searching must not ask Aito for it again. In a browser: docs/verification/shop-search-wait/check.mjs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("the grid's request does not depend on the search words", () => {
  const src = readFileSync(new URL("../app/shop/page.tsx", import.meta.url), "utf8");
  const effects = src.split("useEffect(").slice(1).map((e) => e.slice(0, e.indexOf("]);") + 3));
  const grid = effects.filter((e) => e.includes("/api/shop/grid"));
  assert.equal(grid.length, 1);
  assert.doesNotMatch(grid[0], /\bquery\b/);
});

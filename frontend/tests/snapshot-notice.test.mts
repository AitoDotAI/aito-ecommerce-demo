// td-20261222142227862764: every view served from a precompute snapshot shows the notice when the saved snapshot stands in for live Aito.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const PAGES = ["app/page.tsx", "app/supply/page.tsx", "app/retention/page.tsx"]; // Overview, Supply, Retention: the precomputed views with a page

test("each precomputed view renders the snapshot notice from its data", () => {
  for (const page of PAGES) {
    const src = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
    assert.match(src, /<SnapshotNotice notice=\{data\?\.snapshot_notice\} \/>/, page);
  }
});

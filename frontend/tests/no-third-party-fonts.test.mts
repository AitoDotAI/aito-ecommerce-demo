// Run: node --test frontend/tests/   (./do frontend-test). The fonts are served from our own origin (next/font bundles them at build time), never
// from fonts.googleapis.com / fonts.gstatic.com: a browser that loads Google Fonts sends the visitor's IP to Google (an EU privacy problem for a
// product partners resell), and a slow network to Google held the first screen for seconds in the KPI dashboard's dry run (24.12).
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

const FRONTEND = new URL("..", import.meta.url).pathname;
const GOOGLE_FONTS = /fonts\.(googleapis|gstatic)\.com/;

function files(dir: string, keep: (p: string) => boolean): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (["node_modules", ".next", "out"].includes(name)) return [];
    return statSync(p).isDirectory() ? files(p, keep) : keep(p) ? [p] : [];
  });
}

test("no source file loads fonts from Google", () => {
  const sources = ["app", "components", "lib"].flatMap((d) => files(join(FRONTEND, d), (p) => /\.(tsx?|css|html)$/.test(p)));
  const offenders = sources.filter((p) => GOOGLE_FONTS.test(readFileSync(p, "utf8")));
  assert.deepEqual(offenders, []);
});

test("a built export references no Google Fonts host (skipped when nothing is built)", (t) => {
  const out = join(FRONTEND, "out");
  if (!existsSync(out)) return t.skip("no out/: run `npx next build` first");
  const built = files(out, (p) => /\.(html|css|js)$/.test(p));
  const offenders = built.filter((p) => GOOGLE_FONTS.test(readFileSync(p, "utf8")));
  assert.deepEqual(offenders.map((p) => p.slice(out.length)), []);
});

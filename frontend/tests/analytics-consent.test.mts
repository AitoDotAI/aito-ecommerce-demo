// Run: node --test frontend/tests/   (./do frontend-test). Usage analytics (GA4 and Amplitude) load only on a production host and only after the
// visitor has said yes (Antti 24.12, item 89): before, the GA4 script was in the page for every visitor on every host, localhost included, and
// sent page views to Google before anyone was asked. The rules live in lib/analytics-gate.ts without React, so they are tested without a browser;
// scripts/analytics-consent-verify.cjs checks the same in a real Chrome against a built export.
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

import { CONSENT_KEY, GA_SCRIPT_HOST, analyticsAllowed, consentChoice, isProductionHost, loadGtag, rememberChoice, showConsentPrompt } from "../lib/analytics-gate.ts";

const memory = (initial: Record<string, string> = {}) => {
  const data = { ...initial };
  return { getItem: (key: string) => data[key] ?? null, setItem: (key: string, value: string) => { data[key] = value; }, data };
};
const broken = { getItem: () => { throw new Error("storage blocked"); }, setItem: () => { throw new Error("storage blocked"); } };
const BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36";
const PROD = "ecommerce.demo.aito.ai";

test("local and test hosts are never production", () => {
  for (const host of ["localhost", "127.0.0.1", "[::1]", "::1", "0.0.0.0", "shop.local", "app.localhost", "demo.test", ""]) {
    assert.equal(isProductionHost(host), false, host);
  }
  assert.equal(isProductionHost(PROD), true);
});

test("no analytics on localhost, even after a yes", () => {
  assert.equal(analyticsAllowed({ host: "localhost", userAgent: BROWSER, storage: memory({ [CONSENT_KEY]: "granted" }) }), false);
  assert.equal(analyticsAllowed({ host: "127.0.0.1", userAgent: BROWSER, storage: memory({ [CONSENT_KEY]: "granted" }) }), false);
});

test("no analytics on a production host before the visitor has chosen", () => {
  assert.equal(analyticsAllowed({ host: PROD, userAgent: BROWSER, storage: memory() }), false);
});

test("no analytics after a no", () => {
  assert.equal(analyticsAllowed({ host: PROD, userAgent: BROWSER, storage: memory({ [CONSENT_KEY]: "denied" }) }), false);
});

test("analytics after a yes on a production host", () => {
  assert.equal(analyticsAllowed({ host: PROD, userAgent: BROWSER, storage: memory({ [CONSENT_KEY]: "granted" }) }), true);
});

test("no analytics for a bot or a headless browser", () => {
  assert.equal(analyticsAllowed({ host: PROD, userAgent: "HeadlessChrome/131.0", storage: memory({ [CONSENT_KEY]: "granted" }) }), false);
});

test("blocked storage counts as no choice: no analytics, and the prompt is shown", () => {
  assert.equal(consentChoice(broken), null);
  assert.equal(analyticsAllowed({ host: PROD, userAgent: BROWSER, storage: broken }), false);
  assert.equal(showConsentPrompt({ host: PROD, userAgent: BROWSER, storage: broken }), true);
});

test("an unknown stored value is no choice", () => {
  assert.equal(consentChoice(memory({ [CONSENT_KEY]: "yes please" })), null);
});

test("the prompt shows on a production host until the visitor chooses, never on localhost", () => {
  const storage = memory();
  assert.equal(showConsentPrompt({ host: PROD, userAgent: BROWSER, storage }), true);
  assert.equal(showConsentPrompt({ host: "localhost", userAgent: BROWSER, storage }), false);
  assert.equal(rememberChoice(storage, "denied"), true);
  assert.equal(showConsentPrompt({ host: PROD, userAgent: BROWSER, storage }), false);
  assert.equal(consentChoice(storage), "denied");
});

test("remembering a choice in blocked storage says it was not kept", () => {
  assert.equal(rememberChoice(broken, "granted"), false);
});

function fakeDocument() {
  const appended: { src: string; async: boolean }[] = [];
  return {
    appended,
    createElement: (_tag: string) => ({ src: "", async: false, id: "" }),
    getElementById: (id: string) => (appended.find((s) => (s as { id?: string }).id === id) ?? null),
    head: { appendChild: (el: { src: string; async: boolean }) => { appended.push(el); return el; } },
  };
}

test("loadGtag adds the GA4 script once, only when called", () => {
  const doc = fakeDocument();
  const win: { dataLayer?: unknown[] } = {};
  assert.equal(doc.appended.length, 0);
  loadGtag(doc, win, "G-TEST");
  loadGtag(doc, win, "G-TEST");
  assert.equal(doc.appended.length, 1);
  assert.ok(doc.appended[0].src.startsWith(`https://${GA_SCRIPT_HOST}/gtag/js?id=G-TEST`));
  assert.ok(Array.isArray(win.dataLayer) && win.dataLayer.length >= 2, "js and config are queued");
});

const FRONTEND = new URL("..", import.meta.url).pathname;
function files(dir: string, keep: (p: string) => boolean): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (["node_modules", ".next", "out"].includes(name)) return [];
    return statSync(p).isDirectory() ? files(p, keep) : keep(p) ? [p] : [];
  });
}

test("only lib/analytics-gate.ts names the GA4 script host: no page or layout loads it directly", () => {
  const sources = ["app", "components", "lib"].flatMap((d) => files(join(FRONTEND, d), (p) => /\.(tsx?|html)$/.test(p)));
  const offenders = sources.filter((p) => !p.endsWith("lib/analytics-gate.ts") && readFileSync(p, "utf8").includes("googletagmanager"));
  assert.deepEqual(offenders.map((p) => p.slice(FRONTEND.length)), []);
});

test("a built export's HTML has no GA4 script tag (skipped when nothing is built)", (t) => {
  const out = join(FRONTEND, "out");
  if (!existsSync(out)) return t.skip("no out/: run `npx next build` first");
  const html = files(out, (p) => p.endsWith(".html"));
  const offenders = html.filter((p) => /<script[^>]+googletagmanager/.test(readFileSync(p, "utf8")));
  assert.deepEqual(offenders.map((p) => p.slice(out.length)), []);
});

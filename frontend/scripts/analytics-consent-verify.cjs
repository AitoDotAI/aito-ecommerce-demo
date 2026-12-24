/**
 * Real-Chrome check that usage analytics (GA4, Amplitude) load only on a production host and only after the visitor's yes (Antti 24.12, item 89;
 * lib/analytics-gate.ts). Serves the built export (out/) on loopback and opens it twice: as localhost, and as a production-like host name that
 * Chrome resolves to the same loopback server (--host-resolver-rules, so nothing is looked up). Every request that leaves the loopback server is
 * recorded and ABORTED, so nothing reaches Google or Amplitude, even on the "allow" path.
 *
 *   cd frontend && npx next build --webpack && CHROME_PATH=<chrome> node scripts/analytics-consent-verify.cjs
 *
 * Exit 1 on any failed check. Opt-in (not in CI): it needs a Chrome.
 */

const { chromium } = require("playwright-core");
const fs = require("fs");
const http = require("http");
const path = require("path");

const OUT = path.resolve(__dirname, "../out");
const PORT = Number(process.env.CONSENT_VERIFY_PORT ?? 8616);
const PROD_HOST = "consent-verify.aito.ai";   // resolved to 127.0.0.1 by Chrome below; never looked up
const UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";   // not "Headless": bots get nothing
const ANALYTICS = /googletagmanager|google-analytics|doubleclick|amplitude/;

function serve() {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml",
                  ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2", ".txt": "text/plain" };
  return http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    if (url.pathname.startsWith("/api/")) { res.writeHead(404, { "content-type": "application/json" }); return res.end("{}"); }
    let file = path.join(OUT, decodeURIComponent(url.pathname));
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file) && fs.existsSync(`${file}.html`)) file = `${file}.html`;
    if (!fs.existsSync(file)) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  }).listen(PORT, "127.0.0.1");
}

const results = [];
const check = (name, ok, detail = "") => { results.push({ name, ok, detail }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`); };

async function context(browser, host) {
  const ctx = await browser.newContext({ userAgent: UA, viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("ecom.tourSeen", "1"); } catch (e) { console.warn(e); } });
  const outbound = [];
  await ctx.route("**/*", (route) => {
    const u = new URL(route.request().url());
    const local = (u.hostname === "localhost" || u.hostname === PROD_HOST) && Number(u.port) === PORT;
    if (local) return route.continue();
    outbound.push(u.href);
    return route.abort();
  });
  const page = await ctx.newPage();
  const base = `http://${host}:${PORT}`;
  return { ctx, page, outbound, base };
}

const analyticsIn = (urls) => urls.filter((u) => ANALYTICS.test(u));
const promptShown = (page) => page.$("[data-consent-prompt]").then(Boolean);

(async () => {
  if (!fs.existsSync(OUT)) { console.error("no out/: run `npx next build --webpack` first"); process.exit(1); }
  const server = serve();
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true,
                                          args: [`--host-resolver-rules=MAP ${PROD_HOST} 127.0.0.1`] });
  try {
    // 1. localhost: no prompt, no analytics request, even with a stored yes
    {
      const { ctx, page, outbound, base } = await context(browser, "localhost");
      await page.goto(`${base}/`, { waitUntil: "networkidle" });
      check("localhost: no consent prompt", !(await promptShown(page)));
      await page.evaluate(() => localStorage.setItem("ecom.analyticsConsent", "granted"));
      await page.goto(`${base}/kpis/`, { waitUntil: "networkidle" });
      await page.waitForTimeout(1000);
      check("localhost: no analytics request, even with a stored yes", analyticsIn(outbound).length === 0, analyticsIn(outbound).join(", "));
      await ctx.close();
    }
    // 2. production host, no choice yet: the prompt, and nothing sent across two pages
    {
      const { ctx, page, outbound, base } = await context(browser, PROD_HOST);
      await page.goto(`${base}/`, { waitUntil: "networkidle" });
      await page.waitForSelector("[data-consent-prompt]", { timeout: 10000 }).catch(() => null);
      check("production host: the consent prompt shows", await promptShown(page));
      if (process.env.CONSENT_SHOT) await page.screenshot({ path: process.env.CONSENT_SHOT });
      await page.goto(`${base}/retention/`, { waitUntil: "networkidle" });
      await page.waitForTimeout(1000);
      check("production host: no analytics request before a choice", analyticsIn(outbound).length === 0, analyticsIn(outbound).join(", "));
      // 3. "No thanks": the prompt goes, stays gone, and nothing is sent
      await page.waitForSelector("[data-consent-prompt]", { timeout: 10000 });
      await page.click("[data-consent=denied]");
      check("after No thanks: the prompt closes", !(await promptShown(page)));
      await page.goto(`${base}/`, { waitUntil: "networkidle" });
      await page.waitForTimeout(1000);
      check("after No thanks: not asked again on the next page", !(await promptShown(page)));
      check("after No thanks: no analytics request", analyticsIn(outbound).length === 0, analyticsIn(outbound).join(", "));
      await ctx.close();
    }
    // 4. "Allow": GA4 is requested (and aborted here), and the choice is kept
    {
      const { ctx, page, outbound, base } = await context(browser, PROD_HOST);
      await page.goto(`${base}/`, { waitUntil: "networkidle" });
      await page.waitForSelector("[data-consent-prompt]", { timeout: 10000 });
      check("before Allow: no analytics request", analyticsIn(outbound).length === 0);
      await page.click("[data-consent=granted]");
      await page.waitForTimeout(1000);
      const ga = outbound.filter((u) => /googletagmanager\.com\/gtag\/js/.test(u));
      check("after Allow: the GA4 script is requested (aborted by this check)", ga.length >= 1, ga[0] ?? "none");
      await page.goto(`${base}/kpis/`, { waitUntil: "networkidle" });
      check("after Allow: not asked again", !(await promptShown(page)));
      await ctx.close();
    }
  } finally {
    await browser.close();
    server.close();
  }
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} passed`);
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

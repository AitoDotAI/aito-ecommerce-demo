/**
 * Dry run of the KPI dashboard's session script (docs/kpi-dashboard-script.md): walks its steps in a real Chrome against a live loopback
 * engine and records, per step, what the page says, its kind badges and its time to ready, with a screenshot. It does not judge the wording;
 * the report does.
 *
 * It is also the PREFLIGHT for the session (docs/kpi-dashboard-script.md, "Before the session"): it exits 1 when a check the script relies on
 * fails, so run it on the session laptop after starting the app and before the room opens the page:
 *   - each step is ready within KPI_BUDGET_S (default 3 s; a slower step means the warm-up has not finished: wait and run again);
 *   - nothing leaves localhost (fonts, analytics or anything else: requests to other hosts are recorded and aborted);
 *   - no consent prompt on localhost, no "Couldn't load", no console error;
 *   - no expected number of leavers on screen (Antti 24.12, item 85 (b)).
 *
 *   PYTHONPATH=. uv run python scripts/kpi_verify_server.py --live-aito --live-reads --warm &   # wait for "warm: kpi churn scores"
 *   cd frontend && CHROME_PATH=<chrome> node scripts/kpi-session-dryrun.cjs > dryrun.json
 *
 * The same static server as kpi-dashboard-verify.cjs (its 404 for other /api calls is why the shell shows the sandbox banner).
 */

const { chromium } = require("playwright-core");
const fs = require("fs");
const http = require("http");
const path = require("path");

const OUT = path.resolve(__dirname, "../out");
const SHOTS = path.resolve(__dirname, "../../docs/verification", process.env.KPI_SHOTS ?? "kpi-dashboard/session-dryrun");
const PORT = 8614;
const API = process.env.KPI_API ?? "http://127.0.0.1:8612";
const BASE = `http://localhost:${PORT}`;
const TIMEOUT = Number(process.env.KPI_TIMEOUT_MS ?? 60000);
const BUDGET_S = Number(process.env.KPI_BUDGET_S ?? 3);
// The page shows the count more likely to leave than not; an expected number (the sum of probabilities) stays off screen (item 85 (b)).
const EXPECTED_LEAVERS = /Σ|\bexpected (number|to leave|leavers)|\bexpected\b[^.]{0,40}\bleav/i;
const checks = [];
const check = (name, ok, detail = "") => checks.push({ name, ok, ...(detail ? { detail } : {}) });

function serve() {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml",
                  ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2", ".txt": "text/plain" };
  return http.createServer((req, res) => {
    const url = new URL(req.url, BASE);
    if (url.pathname.startsWith("/api/kpi/v1/")) {
      return http.get(`${API}${url.pathname}${url.search}`, (up) => { res.writeHead(up.statusCode, up.headers); up.pipe(res); })
        .on("error", (e) => { res.writeHead(502, { "content-type": "application/json" }); res.end(JSON.stringify({ error: String(e) })); });
    }
    if (url.pathname.startsWith("/api/")) {
      res.writeHead(404, { "content-type": "application/json" });
      return res.end(JSON.stringify({ error: "not served in this dry run" }));
    }
    let file = path.join(OUT, decodeURIComponent(url.pathname));
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file)) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  }).listen(PORT);
}

const panelReadyFor = (page, word) => page.waitForFunction((w) => {
  const aside = document.querySelector("aside[aria-label]");
  const blocks = [...document.querySelectorAll("section[data-block]")];
  // every block holds the chosen KPI's own answer (data-answer-kpi), not the previous KPI's still on screen for a frame after a click
  return aside && blocks.length === 4 && blocks.every((b) => b.querySelector("[role=alert]") || (b.dataset.answerKpi === w && b.querySelector("[data-kind]")));
}, word, { timeout: TIMEOUT });

const cardsReady = (page) => page.waitForFunction(() => document.querySelectorAll("button[data-kpi] [data-kind]").length === 5, null, { timeout: TIMEOUT });

const blocks = (page) => page.$$eval("section[data-block]", (els) => els.map((e) => ({
  block: e.dataset.block, kind: e.querySelector("[data-kind]")?.dataset.kind ?? null, text: e.innerText.replace(/\s+/g, " ").trim() })));
const cards = (page) => page.$$eval("button[data-kpi]", (els) => els.map((e) => ({
  kpi: e.dataset.kpi, kind: e.querySelector("[data-kind]")?.dataset.kind ?? null, text: e.innerText.replace(/\s+/g, " ").trim() })));

async function fresh(browser) {
  const context = await browser.newContext({ viewport: { width: 1400, height: 1000 } });
  await context.addInitScript(() => { try { localStorage.setItem("ecom.tourSeen", "1"); } catch { /* no storage */ } });
  const outbound = [];
  await context.route("**/*", (route) => {
    const u = new URL(route.request().url());
    if (u.hostname === "localhost" && Number(u.port) === PORT) return route.continue();
    outbound.push(u.href);
    return route.abort();
  });
  const page = await context.newPage();
  const errors = [];
  page.on("console", (m) => { if (m.type() === "error" && !m.text().includes("404")) errors.push(m.text()); });
  return { context, page, errors, outbound };
}

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const server = serve();
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
  const steps = [];
  const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
  try {
    // 1-2: /kpis/ cold: the cards, then revenue's panel
    let { context, page, errors, outbound } = await fresh(browser);
    let t0 = Date.now();
    await page.goto(`${BASE}/kpis/`, { timeout: TIMEOUT, waitUntil: "commit" });   // not "load": that waits for the web fonts (fonts.gstatic.com), not the data
    await cardsReady(page);
    const cardsMs = Date.now() - t0;
    await panelReadyFor(page, "revenue");
    steps.push({ step: "1 cards", ready_s: cardsMs / 1000, cards: await cards(page) });
    steps.push({ step: "2 revenue panel", ready_s: (Date.now() - t0) / 1000, blocks: await blocks(page) });
    await shot(page, "1-2-revenue");
    // a sparkline's hover readout
    const svg = await page.$("button[data-kpi=revenue] svg");
    if (svg) { const b = await svg.boundingBox(); await page.mouse.move(b.x + b.width * 0.6, b.y + b.height / 2); await page.waitForTimeout(300); }
    steps.push({ step: "1 sparkline hover", text: (await page.$eval("button[data-kpi=revenue]", (e) => e.innerText)).replace(/\s+/g, " ") });
    // 3: click churn
    t0 = Date.now();
    await page.click("button[data-kpi=churn]");
    await panelReadyFor(page, "churn");
    const churnS = (Date.now() - t0) / 1000;
    const churnBlocks = await blocks(page);
    steps.push({ step: "3 churn panel (click)", ready_s: churnS, url: page.url(), blocks: churnBlocks });
    check(`cards ready within ${BUDGET_S} s`, cardsMs / 1000 <= BUDGET_S, `${cardsMs / 1000} s`);
    check(`churn panel ready within ${BUDGET_S} s of the click`, churnS <= BUDGET_S, `${churnS} s`);
    check("churn panel: no expected number of leavers", !churnBlocks.some((b) => EXPECTED_LEAVERS.test(b.text)),
          churnBlocks.filter((b) => EXPECTED_LEAVERS.test(b.text)).map((b) => b.text).join(" | "));
    check("churn panel: every block answers (no Couldn't load)", churnBlocks.every((b) => b.kind && !/couldn.t load/i.test(b.text)),
          churnBlocks.filter((b) => !b.kind || /couldn.t load/i.test(b.text)).map((b) => b.block).join(", "));
    check("no consent prompt on localhost", !(await page.$("[data-consent-prompt]")));
    await shot(page, "3-churn");
    steps.push({ step: "console errors (1-3)", errors });
    check("steps 1-3: no console error", errors.length === 0, errors.join(" | "));
    check("steps 1-3: nothing requested from another host", outbound.length === 0, outbound.join(", "));
    await context.close();
    // 4: the dog link, pasted cold
    ({ context, page, errors, outbound } = await fresh(browser));
    t0 = Date.now();
    await page.goto(`${BASE}/kpis/?kpi=churn&segment=pets:dog`, { timeout: TIMEOUT, waitUntil: "commit" });
    await panelReadyFor(page, "churn");
    const dogS = (Date.now() - t0) / 1000;
    const dogBlocks = await blocks(page);
    steps.push({ step: "4 pets:dog link (cold tab)", ready_s: dogS, url: page.url(), blocks: dogBlocks });
    check(`pets:dog link ready within ${BUDGET_S} s`, dogS <= BUDGET_S, `${dogS} s`);
    check("pets:dog: no expected number of leavers", !dogBlocks.some((b) => EXPECTED_LEAVERS.test(b.text)));
    await shot(page, "4-churn-dog");
    steps.push({ step: "console errors (4)", errors });
    check("step 4: no console error", errors.length === 0, errors.join(" | "));
    check("step 4: nothing requested from another host", outbound.length === 0, outbound.join(", "));
    await context.close();
  } finally {
    await browser.close();
    server.close();
  }
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ at: new Date().toISOString(), steps, checks }, null, 1));
  for (const c of checks) console.error(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.detail ? `  (${c.detail})` : ""}`);
  console.error(`${checks.length - failed.length}/${checks.length} preflight checks passed`);
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

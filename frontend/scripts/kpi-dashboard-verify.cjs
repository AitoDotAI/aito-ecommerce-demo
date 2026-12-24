/**
 * Adversary verification of the KPI dashboard (ADR 0065): tries to break /kpis/, records what it tried, and writes screenshots.
 *
 *   PYTHONPATH=. uv run python scripts/kpi_verify_server.py &        # the real KPI routes on loopback, NO Aito (see its docstring)
 *   cd frontend && npx next build --webpack && node scripts/kpi-dashboard-verify.cjs
 *
 * Serves the static export, sends /api/kpi/v1 to the loopback KPI server and answers every other /api call with a 404, so nothing reaches
 * Aito or a shared host. Faults (an engine error, a failed series) are injected per test with Playwright routes. Prints one line per check
 * and a JSON summary; exits 1 on any failure. Screenshots go to docs/verification/kpi-dashboard/.
 */

const { chromium } = require("playwright-core");
const fs = require("fs");
const http = require("http");
const path = require("path");

const OUT = path.resolve(__dirname, "../out");
// KPI_SHOTS: another folder for a run against a live engine (kpi_verify_server.py --live-aito), so the fixture run's screenshots stay.
const SHOTS = path.resolve(__dirname, "../../docs/verification", process.env.KPI_SHOTS ?? "kpi-dashboard");
const PORT = 8613;
const API = process.env.KPI_API ?? "http://127.0.0.1:8612";
const BASE = `http://localhost:${PORT}`;
// A live engine scores every active customer for the churn forecast and again for the actions: allow it longer (KPI_TIMEOUT_MS).
const TIMEOUT = Number(process.env.KPI_TIMEOUT_MS ?? 15000);
const KPIS = ["revenue", "margin", "orders", "aov", "churn"];

function findChrome() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const root = path.join(process.env.HOME, ".cache/ms-playwright");
  for (const dir of fs.readdirSync(root).filter((d) => d.startsWith("chromium-")).sort().reverse()) {
    for (const sub of ["chrome-linux/chrome", "chrome-linux64/chrome"]) {
      const p = path.join(root, dir, sub);
      if (fs.existsSync(p)) return p;
    }
  }
  throw new Error("chromium not found: set CHROME_PATH");
}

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
      return res.end(JSON.stringify({ error: "not served in this verification" }));
    }
    let file = path.join(OUT, decodeURIComponent(url.pathname));
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file)) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  }).listen(PORT);
}

async function api(p) {
  const r = await fetch(`${API}${p}`);
  return { status: r.status, body: await r.json() };
}

const results = [];
function check(name, ok, detail = "") {
  results.push({ name, ok: !!ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
}

async function open(browser, url, { width = 1400, height = 1000, routes = [] } = {}) {
  const context = await browser.newContext({ viewport: { width, height } });
  // The first-visit tour (lib/tour.ts) opens once per visitor and would cover the panel in every screenshot: mark it seen.
  await context.addInitScript(() => { try { localStorage.setItem("ecom.tourSeen", "1"); } catch { /* no storage */ } });
  const page = await context.newPage();
  const requests = [];
  const consoleErrors = [];
  page.on("request", (r) => { if (r.url().includes("/api/kpi/v1/")) requests.push(r.url()); });
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
  for (const [pattern, handler] of routes) await page.route(pattern, handler);
  await page.goto(`${BASE}${url}`, { timeout: TIMEOUT });
  return { context, page, requests, consoleErrors };
}

async function panelReady(page) {
  await page.waitForFunction(() => {
    const blocks = [...document.querySelectorAll("section[data-block]")];
    return blocks.length === 4 && blocks.every((b) => !b.querySelector("div[style*='border-light']"));
  }, null, { timeout: TIMEOUT });
}

async function cardsReady(page) {
  await page.waitForFunction((n) => document.querySelectorAll("button[data-kpi] [data-kind]").length === n, KPIS.length, { timeout: TIMEOUT });
}

const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const server = serve();
  const browser = await chromium.launch({ executablePath: findChrome() });
  try {
    const choices = (await api("/api/kpi/v1/choices")).body;

    // 1. A cold load: five cards, each with a number, a month, a kind and a line; the default KPI's panel with four labelled blocks.
    {
      const { context, page, consoleErrors, requests } = await open(browser, "/kpis/");
      await cardsReady(page);
      await panelReady(page);
      await page.waitForTimeout(1000);                       // let any second round of requests show up
      const seen = {};
      for (const u of requests) { const k = new URL(u).pathname + new URL(u).search; seen[k] = (seen[k] ?? 0) + 1; }
      const twice = Object.entries(seen).filter(([, n]) => n > 1).map(([k, n]) => `${k} ×${n}`);
      check("a cold load asks each answer once", twice.length === 0, twice.join("; ").slice(0, 300) || `${requests.length} requests`);
      const cards = await page.$$eval("button[data-kpi]", (els) => els.map((e) => ({ kpi: e.dataset.kpi, text: e.innerText, line: !!e.querySelector("svg path") })));
      check("five KPI cards, in the plan's order", JSON.stringify(cards.map((c) => c.kpi)) === JSON.stringify(KPIS));
      check("every card has a sparkline", cards.every((c) => c.line));
      for (const k of KPIS) {
        const s = (await api(`/api/kpi/v1/series?kpi=${k}`)).body;
        const last = s.points.at(-1);
        const text = cards.find((c) => c.kpi === k).text;
        const want = k === "churn" ? `${(last.value * 100).toFixed(1)} %` : k === "aov" ? `€${last.value.toFixed(2)}`
          : k === "orders" ? last.value.toLocaleString("en-GB") : `€${Math.round(last.value).toLocaleString("en-GB")}`;
        check(`${k} card shows the API's latest value`, text.includes(want), `${want} for ${last.month}`);
      }
      const blocks = await page.$$eval("section[data-block]", (els) => els.map((e) => ({ title: e.dataset.block, kind: e.querySelector("[data-kind]")?.dataset.kind })));
      check("the panel's four blocks are in the plan's order", JSON.stringify(blocks.map((b) => b.title)) === JSON.stringify(["Why it moved", "Top drivers", "Next month", "Top actions"]));
      check("every block carries a kind badge", blocks.every((b) => b.kind), blocks.map((b) => `${b.title}: ${b.kind}`).join("; "));
      check("no console errors on a cold load", consoleErrors.filter((e) => !e.includes("404")).length === 0, consoleErrors.join(" | ").slice(0, 200));
      await shot(page, "01-revenue");
      await context.close();
    }

    // 2. Each KPI: the panel shows each API answer, or the API's own reason when it has none.
    for (const k of KPIS) {
      const started = Date.now();
      const { context, page } = await open(browser, `/kpis/?kpi=${k}`);
      await cardsReady(page);
      await panelReady(page);
      const readyMs = Date.now() - started;
      check(`${k} · the panel is ready (measured, not a bar)`, true, `${(readyMs / 1000).toFixed(1)} s from a cold load`);
      const unavailable = await page.$$eval("section[data-block]", (els) => els.map((e) => [e.dataset.block, e.querySelector("[data-unavailable=block]")?.innerText ?? null]));
      const latest = (await api(`/api/kpi/v1/series?kpi=${k}`)).body.points.at(-1).month;
      const want = {
        "Why it moved": (await api(`/api/kpi/v1/why-moved?kpi=${k}&month=${latest}`)).body,
        "Top drivers": (await api(`/api/kpi/v1/drivers?kpi=${k}`)).body,
        "Next month": (await api(`/api/kpi/v1/forecast?kpi=${k}`)).body,
        "Top actions": (await api(`/api/kpi/v1/actions?kpi=${k}`)).body,
      };
      for (const [block, shown] of unavailable) {
        const a = want[block];
        const ok = a.available ? shown === null : shown !== null && shown.includes(a.reason);
        check(`${k} · ${block}: ${a.available ? "answered" : "shows the API's reason"}`, ok, a.available ? "" : a.reason.slice(0, 70));
      }
      const pressed = await page.$eval(`button[data-kpi=${k}]`, (e) => e.getAttribute("aria-pressed"));
      check(`${k} opened from the URL is the selected card`, pressed === "true");
      if (want["Why it moved"].available) {
        const lift = await page.$eval("section[data-block='Why it moved']", (e) => e.querySelector("[data-unavailable=unusual]")?.innerText ?? "");
        check(`${k} · Why it moved: the Aito lift says it is not available, with the reason`, lift.includes(want["Why it moved"].unusual.reason));
      }
      await shot(page, `02-${k}`);
      await context.close();
    }

    // 3. A segment: the URL carries it, every series request carries it, and the cards change to the segment's numbers.
    {
      const { context, page, requests } = await open(browser, "/kpis/");
      await cardsReady(page);
      await panelReady(page);
      requests.length = 0;
      await page.selectOption("#kpi-segment", "pets:dog");
      await page.waitForFunction(() => location.search.includes("segment="), null, { timeout: TIMEOUT });
      await cardsReady(page);
      await panelReady(page);
      const url = new URL(page.url());
      check("choosing a segment puts it in the URL", url.searchParams.get("segment") === "pets:dog", url.search);
      const series = requests.filter((r) => r.includes("/series"));
      check("every series request after the choice carries the segment", series.length === 5 && series.every((r) => new URL(r).searchParams.get("segment") === "pets:dog"), `${series.length} requests`);
      const panelReqs = requests.filter((r) => !r.includes("/series") && !r.includes("/choices"));
      check("the panel's requests carry the segment", panelReqs.length >= 4 && panelReqs.every((r) => new URL(r).searchParams.get("segment") === "pets:dog"), `${panelReqs.length} requests`);
      const dog = (await api("/api/kpi/v1/series?kpi=revenue&segment=pets:dog")).body.points.at(-1).value;
      const text = await page.$eval("button[data-kpi=revenue]", (e) => e.innerText);
      check("the revenue card shows the segment's revenue", text.includes(`€${Math.round(dog).toLocaleString("en-GB")}`));
      const why = await page.$eval("section[data-block='Why it moved']", (e) => e.innerText);
      check("why it moved for a pets segment is split by channel only", why.includes("By channel") && !why.includes("By pet household"));
      await shot(page, "03-segment-dog");
      await context.close();
    }

    // 4. A pasted link opens the same view cold; back and forward step through the choices.
    {
      const { context, page } = await open(browser, "/kpis/?kpi=churn&segment=pets%3Acat");
      await cardsReady(page);
      await panelReady(page);
      check("a pasted link selects its KPI", await page.$eval("button[data-kpi=churn]", (e) => e.getAttribute("aria-pressed")) === "true");
      check("a pasted link selects its segment", await page.$eval("#kpi-segment", (e) => e.value) === "pets:cat");
      await page.click("button[data-kpi=margin]");
      await page.click("button[data-kpi=orders]");
      await page.goBack();
      await page.waitForFunction(() => new URLSearchParams(location.search).get("kpi") === "margin", null, { timeout: TIMEOUT });
      check("back returns to the KPI chosen before", await page.$eval("button[data-kpi=margin]", (e) => e.getAttribute("aria-pressed")) === "true");
      await page.goForward();
      await page.waitForFunction(() => new URLSearchParams(location.search).get("kpi") === "orders", null, { timeout: TIMEOUT });
      check("forward returns to the later KPI", await page.$eval("button[data-kpi=orders]", (e) => e.getAttribute("aria-pressed")) === "true");
      await context.close();
    }

    // 5. Wrong choices in a link.
    {
      const { context, page } = await open(browser, "/kpis/?kpi=profit");
      await cardsReady(page);
      check("an unknown KPI in the link falls back to revenue", await page.$eval("button[data-kpi=revenue]", (e) => e.getAttribute("aria-pressed")) === "true");
      await context.close();
    }
    {
      const { context, page } = await open(browser, "/kpis/?segment=pets%3Ahamster");
      await page.waitForSelector("text=Couldn't load the KPIs", { timeout: TIMEOUT });
      const body = await page.innerText("body");
      check("an unknown segment value shows the API's refusal with the choices", body.includes("hamster") && body.includes("aquarium"), body.match(/pets 'hamster'[^\n]*/)?.[0]?.slice(0, 100));
      await shot(page, "05-unknown-segment");
      await context.close();
    }

    // 6. Faults: the engine fails for one block; a series read fails.
    {
      const engine = [["**/api/kpi/v1/drivers**", (r) => r.fulfill({ status: 502, contentType: "application/json",
        body: JSON.stringify({ error: { code: "engine", message: "the data could not be read (AitoError, status 503)" } }) })]];
      const { context, page } = await open(browser, "/kpis/?kpi=churn", { routes: engine });
      await cardsReady(page);
      await page.waitForSelector("section[data-block='Top drivers'] [role=alert]", { timeout: TIMEOUT });
      const t = await page.$eval("section[data-block='Top drivers']", (e) => e.innerText);
      check("an engine error in one block is shown in that block, with the route", t.includes("Couldn't load") && t.includes("/api/kpi/v1/drivers"), t.slice(0, 120));
      check("the engine error's message is shown in words", t.includes("the data could not be read (AitoError, status 503)") && !t.includes("[object Object]"));
      await panelReady(page).catch(() => {});
      const others = await page.$$eval("section[data-block]", (els) => els.filter((e) => e.dataset.block !== "Top drivers").map((e) => !e.querySelector("[role=alert]")));
      check("the other blocks still answer", others.every(Boolean));
      await shot(page, "06-engine-error-in-a-block");
      await context.close();
    }
    {
      const failing = [["**/api/kpi/v1/series?kpi=margin**", (r) => r.fulfill({ status: 503, contentType: "application/json",
        body: JSON.stringify({ error: { code: "read", message: "only 4000 of 35972 order_lines rows were read" } }) })]];
      const { context, page } = await open(browser, "/kpis/", { routes: failing });
      await page.waitForSelector("text=Couldn't load the KPIs", { timeout: TIMEOUT });
      const body = await page.innerText("body");
      check("a failed series read is shown with the route and the KPI, not a blank grid", body.includes("/api/kpi/v1/series (margin)"), body.match(/\/api\/kpi\/v1\/series \(margin\)[^\n]*/)?.[0]?.slice(0, 120));
      await context.close();
    }

    // 7. Phone width: no sideways scroll.
    {
      const { context, page } = await open(browser, "/kpis/?kpi=revenue", { width: 375, height: 812 });
      await cardsReady(page);
      await panelReady(page);
      const [sw, iw] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      check("no horizontal scroll at 375 px", sw <= iw, `${sw} ≤ ${iw}`);
      await shot(page, "07-phone");
      await context.close();
    }

    // 8. Wording over every KPI view: no lead claimed, no probability without its basis, no "undefined"/"NaN".
    {
      const texts = [];
      for (const k of KPIS) {
        for (const seg of ["", "&segment=channel%3Aemail"]) {
          const { context, page } = await open(browser, `/kpis/?kpi=${k}${seg}`);
          await cardsReady(page);
          await panelReady(page);
          texts.push([`${k}${seg}`, await page.innerText("main").catch(() => page.innerText("body"))]);
          await context.close();
        }
      }
      const bad = (re) => texts.filter(([, t]) => re.test(t)).map(([v]) => v);
      check("no view claims a lead", bad(/\bleads?\b/i).length === 0, bad(/\bleads?\b/i).join(", "));
      const bare = texts.filter(([, t]) => (t.match(/P = /g) ?? []).length !== (t.match(/replayed months were above this month \(P = /g) ?? []).length).map(([v]) => v);
      check("every probability is shown with its basis", bare.length === 0, bare.join(", "));
      check("no undefined or NaN on any view", bad(/undefined|NaN/).length === 0, bad(/undefined|NaN/).join(", "));
    }
  } finally {
    await browser.close();
    server.close();
  }
  const failed = results.filter((r) => !r.ok);
  console.log(JSON.stringify({ checks: results.length, failed: failed.length }));
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

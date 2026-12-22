// Hand-driven adversary pass for the Acquisition decision card (docs/notes/decision-per-screen-proposals.md, (a)): real Chrome against the built static
// frontend, every /api call stubbed. Run: CHROME_PATH=<chrome> PLAYWRIGHT_MODULE=<dir of playwright-core> node check.mjs http://127.0.0.1:<port> <shots dir>
// against `python3 -m http.server --bind 127.0.0.1 <port>` in frontend/out/ after `next build`. Not in CI (needs a browser).
const { chromium } = await import(`${process.env.PLAYWRIGHT_MODULE}/index.mjs`)
const BASE = process.argv[2], SHOTS = process.argv[3]
const results = []
const check = (name, ok, detail = '') => { results.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`) }
const src = (source, conv, reg) => ({ source, sessions: conv[1], conversion: { successes: conv[0], total: conv[1], low: conv[2], high: conv[3] },
  labelled_customers: reg[1], regular: { successes: reg[0], total: reg[1], low: reg[2], high: reg[3] }, predicted_regular: 0.15, source_lift: 1.1, landing: [] })
const organic = src('organic_search', [300, 10000, 0.027, 0.034], [84, 400, 0.17, 0.25])
const paid = src('paid_search', [400, 10000, 0.036, 0.044], [36, 400, 0.066, 0.12])
const email = src('email', [50, 2000, 0.019, 0.033], [20, 100, 0.13, 0.29])
const section = (sources) => ({ sources, regular_basket: [], regular_basket_significance: { tested: 3, z: 2.39, family_confidence: 0.95 }, queries_sent: 4,
  example_query: { from: 'customers', where: {}, relate: 'first_source', limit: 10 } })
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true })
async function open(answer, viewport = { width: 1280, height: 900 }) {
  const ctx = await browser.newContext({ viewport }); const page = await ctx.newPage()
  await page.addInitScript(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} })
  await page.route('**/api/**', (r) => {
    const u = new URL(r.request().url())
    if (u.pathname.startsWith('/api/acquisition') && answer) return r.fulfill({ status: answer.status ?? 200, contentType: 'application/json', body: JSON.stringify(answer.body) })
    return r.fulfill({ status: 503, contentType: 'application/json', body: '{"error":"stub"}' })
  })
  await page.goto(`${BASE}/acquisition/`, { waitUntil: 'networkidle' })
  return { page, ctx }
}
const main = (page) => page.locator('main, .fade-in').first()
{ const { page, ctx } = await open({ body: section([paid, organic]) })   // Organic's interval (17–25 %) is clear of Paid search's (7–12 %)
  const t = await main(page).innerText()
  check('1 a clear lead: "Organic search brings the customers who stay" (the page\'s label, not the raw id)', /Organic search brings the customers who stay/.test(t))
  check('2 its share, interval and n: 21 %, 17–25 %, 400 customers', /21 % of its customers stayed \(3 or more orders in their first 6 months; 95 % interval 17–25 %, 400 customers\)/.test(t))
  check('3 the best converter is contrasted: Paid search converts 4 %, 9 % stayed', /Paid search converts the most new visitors \(4 %\), but 9 % of its customers stayed/.test(t))
  check('4 the ranking line lists the sources by who stays', /Ranked by customers who stay: Organic search · Paid search/.test(t))
  check('5 no spend or ROI claim anywhere on the page, except the stated absence of spend data', !/ROI|return on spend[^,]|budget|€|spend on what keeps/i.test(t.replace('not by return on spend', '')) && /no spend data/.test(t))
  check('6 the old "spend on what keeps them" sentence is gone', !/spend on what keeps them/.test(t))
  check('7 the sources table still renders under the card', /Becomes regular/.test(t) && /Organic search/.test(await page.locator('table').innerText()))
  await page.screenshot({ path: `${SHOTS}/01-clear-lead.png`, fullPage: false })
  await ctx.close() }
{ const { page, ctx } = await open({ body: section([paid, organic, email]) })   // Email 20 % (13–29 %) overlaps Organic 21 % (17–25 %)
  const t = await main(page).innerText()
  check('8 overlapping intervals: no lead claimed, all three ranked', /No source clearly keeps more of its customers/.test(t) && /Organic search and Email keep about as many/.test(t) && !/brings the customers who stay/.test(t) && /Ranked by customers who stay: Organic search · Email · Paid search/.test(t))
  await page.screenshot({ path: `${SHOTS}/02-no-clear-lead.png`, fullPage: false })
  await ctx.close() }
{ const none = src('affiliate', [10, 500, 0.01, 0.04], [0, 0, 0, 0])
  const { page, ctx } = await open({ body: section([organic, none]) })
  const t = await main(page).innerText()
  check('9 fewer than two comparable sources: no decision, the table still shows', !/brings the customers who stay|No source clearly keeps/.test(t) && /Becomes regular/.test(t))
  await ctx.close() }
{ const { page, ctx } = await open({ status: 500, body: { error: 'Aito returned 500' } })
  const t = await page.locator('body').innerText()
  check('10 the endpoint failing: no card, the page shows its error', /Couldn't load Acquisition/.test(t) && !/customers who stay:/.test(t))
  await ctx.close() }
{ const { page, ctx } = await open({ body: section([paid, organic, email]) }, { width: 390, height: 844 })
  const sw = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  check('11 390×844: no horizontal page scroll (the table scrolls in its card)', sw <= 0, `${sw}px`)
  await page.screenshot({ path: `${SHOTS}/03-mobile.png`, fullPage: false })
  await ctx.close() }
await browser.close()
const failed = results.filter((r) => !r.ok).length
console.log(`\n${results.length - failed}/${results.length} passed`)
process.exit(failed ? 1 : 0)

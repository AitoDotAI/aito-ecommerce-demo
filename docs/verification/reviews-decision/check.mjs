// Hand-driven adversary pass for the Reviews decision card (docs/notes/decision-per-screen-proposals.md, (a)): real Chrome against the built static
// frontend, every /api call stubbed. Run: CHROME_PATH=<chrome> PLAYWRIGHT_MODULE=<dir of playwright-core> node check.mjs http://127.0.0.1:<port> <shots dir>
// against `python3 -m http.server --bind 127.0.0.1 <port>` in frontend/out/ after `next build`. Not in CI (needs a browser).
const { chromium } = await import(`${process.env.PLAYWRIGHT_MODULE}/index.mjs`)
const BASE = process.argv[2], SHOTS = process.argv[3]
const results = []
const check = (name, ok, detail = '') => { results.push({ name, ok }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`) }
const section = (rows = []) => ({ significance: { tested: 3, z: 2.39, family_confidence: 0.95 }, queries_sent: 1, example_query: { endpoint: '_relate', body: { from: 'customer_months' } },
  selected: 'churned_in_3_months', options: [], rows, fields_without_clear_effect: [], clustering: { customers: 2000, rows_per_customer: 6, intra_customer_correlation: 0.05, design_effect: 1.25 } })
const NEG = { field: 'had_negative_review', value: 'true', lift: 2.1, interval_low: 1.6, interval_high: 2.8, rows_with_value: 300, condition_rows: 2000 }
const reply = (verdict, r, lo, hi) => ({ replied_months: 400, replied_churned: 40, unreplied_months: 600, unreplied_churned: 97, risk_ratio: r, interval_low: lo, interval_high: hi, verdict })
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true })
async function open(stub, viewport = { width: 1280, height: 900 }) {
  const ctx = await browser.newContext({ viewport }); const page = await ctx.newPage()
  await page.addInitScript(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} })
  const asked = []
  await page.route('**/api/**', async (r) => {
    const u = new URL(r.request().url()); asked.push(u.pathname + u.search)
    const a = stub(u)
    if (a === undefined) return r.fulfill({ status: 503, contentType: 'application/json', body: '{"error":"stub"}' })
    return r.fulfill({ status: a.status ?? 200, contentType: 'application/json', body: JSON.stringify(a.body ?? a) })
  })
  await page.goto(`${BASE}/reviews/`, { waitUntil: 'networkidle' })
  return { page, ctx, asked }
}
const stubWith = (replyBody, churnRows = [NEG]) => (u) => {
  if (u.pathname === '/api/reviews/reply-effect') return replyBody
  if (u.pathname === '/api/reviews') return section(u.searchParams.get('section') === 'churn' ? churnRows : [])
}
const card = (page) => page.locator('.card', { has: page.locator('.page-title') }).first()

// 1-5: fewer leave
{ const { page, ctx } = await open(stubWith(reply('fewer leave', 0.62, 0.45, 0.85)))
  const text = await card(page).innerText().catch(() => '')
  check('1 fewer leave: the card says "Reply to negative reviews first"', /Reply to negative reviews first/.test(text), text.split('\n')[0])
  check('2 its shares are the stubbed counts (10 % vs 16 %) with the ratio and interval', /10 %[\s\S]*16 %/.test(text) && /×0\.62 \(95 % interval 0\.45–0\.85\)/.test(text))
  check('3 it carries the negative-review lift from the churn section', /leave 2\.1× as often \(1\.6–2\.8\)/.test(text))
  const link = page.getByRole('link', { name: /Open Review triage/ })
  check('4 the action links to Review triage', (await link.count()) === 1 && (await link.getAttribute('href'))?.startsWith('/review-triage'))
  check('5 no "How well?" link: no evidence page measures this decision', (await card(page).getByRole('link', { name: /How well/ }).count()) === 0)
  await page.screenshot({ path: `${SHOTS}/01-fewer-leave.png`, fullPage: false })
  await link.click(); await page.waitForURL(/review-triage/, { timeout: 5000 }).catch(() => {})
  check('6 clicking the action opens Review triage', /\/review-triage/.test(page.url()), page.url())
  await ctx.close() }
// tie
{ const { page, ctx } = await open(stubWith(reply('a tie', 0.9, 0.6, 1.3)))
  const text = await card(page).innerText().catch(() => '')
  check('7 a tie: "No reply rule yet", with the reason and no action link (in the card; the sidebar has its own Review triage entry)', /No reply rule yet/.test(text) && /doesn't show whether replying/.test(text) && (await card(page).getByRole('link', { name: /Review triage/ }).count()) === 0)
  await page.screenshot({ path: `${SHOTS}/02-tie.png`, fullPage: false })
  await ctx.close() }
// more leave
{ const { page, ctx } = await open(stubWith(reply('more leave', 1.4, 1.1, 1.8)))
  const text = await card(page).innerText().catch(() => '')
  check('8 more leave: says so, never "Reply ... first", no action link', /more customers leave/.test(text) && !/Reply to negative reviews first/.test(text) && (await card(page).getByRole('link', { name: /Review triage/ }).count()) === 0)
  await ctx.close() }
// no clear negative-review lift
{ const { page, ctx } = await open(stubWith(reply('fewer leave', 0.62, 0.45, 0.85), []))
  const text = await card(page).innerText().catch(() => '')
  check('9 without the negative-review row the card leaves that sentence out', /Reply to negative reviews first/.test(text) && !/wrote a negative review leave/.test(text))
  await ctx.close() }
// reply-effect fails
{ const { page, ctx } = await open((u) => (u.pathname === '/api/reviews/reply-effect' ? { status: 500, body: { error: 'Aito returned 500' } } : u.pathname === '/api/reviews' ? section([NEG]) : undefined))
  const body = await page.locator('body').innerText()
  check('10 the reply comparison failing: no decision card, the page shows its error', !/Reply to negative reviews first|No reply rule yet|Replies are not keeping/.test(body) && /Couldn't load Reviews/.test(body))
  await page.screenshot({ path: `${SHOTS}/03-error.png`, fullPage: false })
  await ctx.close() }
// the rest of the page still renders
{ const { page, ctx } = await open(stubWith(reply('fewer leave', 0.62, 0.45, 0.85)))
  const titles = await page.locator('body').innerText()
  check('11 the four existing sections still render under the card', ['Stars and clicks', 'Stars and purchases', 'NPS detractors', 'Churn after reviews'].every((t) => titles.includes(t)))
  await ctx.close() }
// narrow
{ const { page, ctx } = await open(stubWith(reply('fewer leave', 0.62, 0.45, 0.85)), { width: 390, height: 844 })
  const sw = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  check('12 390×844: no horizontal page scroll with the card', sw <= 0, `${sw}px`)
  const box = await card(page).boundingBox()
  check('13 390×844: the card fits the viewport width', box !== null && box.x >= 0 && box.x + box.width <= 390, JSON.stringify(box))
  await page.screenshot({ path: `${SHOTS}/04-mobile.png`, fullPage: false })
  await ctx.close() }
await browser.close()
const failed = results.filter((r) => !r.ok).length
console.log(`\n${results.length - failed}/${results.length} passed`)
process.exit(failed ? 1 : 0)

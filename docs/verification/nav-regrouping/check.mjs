// Hand-driven adversary pass for the nav regrouping: real Chrome against the built static frontend, every /api call stubbed (503).
// Run: CHROME_PATH=<chrome> PLAYWRIGHT_MODULE=<dir of playwright-core> node check.mjs http://127.0.0.1:<port> <shots dir>
// against `python3 -m http.server --bind 127.0.0.1 <port>` in frontend/out/ after `next build` (static export). Not in CI (needs a browser).
const { chromium } = await import(`${process.env.PLAYWRIGHT_MODULE}/index.mjs`)
const BASE = process.argv[2], SHOTS = process.argv[3]
const results = []
const check = (name, ok, detail = '') => { results.push({ name, ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`) }
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true })
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } })
const notFound = []
const page = await ctx.newPage()
await page.route('**/api/**', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{"error":"stubbed for the nav check"}' }))
page.on('response', r => { if (r.status() === 404) notFound.push(r.url()) })
const nav = async () => page.$$eval('nav[aria-label="Main navigation"] .nav-heading', hs => hs.map(h => ({
  heading: h.querySelector('.nav-heading-label')?.textContent?.trim(),
  groups: [...h.querySelectorAll('.nav-section')].map(s => ({ label: s.querySelector('.nav-section-label')?.textContent?.trim() ?? null,
    items: [...s.querySelectorAll('a.nav-item')].map(a => ({ text: a.textContent.trim(), href: a.getAttribute('href') })) })) })))
await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
await page.evaluate(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} })
const n = await nav()
const group = (label) => n.flatMap(h => h.groups).find(g => g.label === label)
const hrefsOf = (label) => (group(label)?.items ?? []).map(i => i.href.replace(/\/$/, '') || '/')
check('1 headings: "360° intelligent ecommerce" then "How we know"; no "Evidence" heading', JSON.stringify(n.map(h => h.heading)) === JSON.stringify(['360° intelligent ecommerce', 'How we know']), JSON.stringify(n.map(h => h.heading)))
check('2 "The storefront" group holds only Shop', JSON.stringify(hrefsOf('The storefront')) === '["/shop"]', JSON.stringify(hrefsOf('The storefront')))
check('3 "Run the shop" no longer lists Analytics', group('Run the shop') && !hrefsOf('Run the shop').includes('/customers'), JSON.stringify(hrefsOf('Run the shop')))
check('4 "Explore" group holds only Analytics', JSON.stringify(hrefsOf('Explore')) === '["/customers"]', JSON.stringify(hrefsOf('Explore')))
check('5 "How it works" holds Query patterns', JSON.stringify(hrefsOf('How it works')) === '["/query-patterns"]', JSON.stringify(hrefsOf('How it works')))
const ps = n.flatMap(h => h.groups).flatMap(g => g.items).find(i => i.href.startsWith('/evidence/personalised-search'))
check('6 personalised-search entry says it is the earlier query', /earlier query/.test(ps?.text ?? ''), ps?.text)
const all = n.flatMap(h => h.groups).flatMap(g => g.items)
check('7 no link is listed twice, and the count is unchanged (19 entries before)', new Set(all.map(i => i.href)).size === all.length && all.length === 19, `${all.length} entries`)
await page.screenshot({ path: `${SHOTS}/01-sidebar-desktop.png`, clip: { x: 0, y: 0, width: 300, height: 900 } })
// every nav link opens a built page (not the 404 page)
let broken = []
for (const i of all) {
  const res = await page.goto(`${BASE}${i.href}`, { waitUntil: 'domcontentloaded' })
  const title = await page.title()
  if (!res || res.status() !== 200 || /404|not be found/i.test(await page.locator('body').innerText().catch(() => ''))) broken.push(`${i.href} (${res?.status()}, ${title})`)
}
check('8 every nav entry opens a built page', broken.length === 0, broken.join('; '))
await page.goto(`${BASE}/customers/`, { waitUntil: 'networkidle' })
const active = await page.$$eval('a.nav-item.active', as => as.map(a => ({ text: a.textContent.trim(), group: a.closest('.nav-section')?.querySelector('.nav-section-label')?.textContent?.trim() })))
check('9 on /customers the one active entry is Analytics, in the Explore group', active.length === 1 && active[0].text.endsWith('Analytics') && active[0].group === 'Explore', JSON.stringify(active))
const fpLinks = await page.$$eval('a[href^="/feedback-patterns"]', as => as.length)
check('10 Analytics page links nowhere to /feedback-patterns/ (stubbed API: the component may not render; see the report)', fpLinks === 0, `${fpLinks} links`)
await page.screenshot({ path: `${SHOTS}/02-analytics-under-explore.png`, fullPage: false })
await page.goto(`${BASE}/feedback-patterns/`, { waitUntil: 'domcontentloaded' })
check('11 /feedback-patterns/ still opens by its address (unlinked, not removed)', (await page.title()) !== '' && !(await page.locator('body').innerText()).match(/could not be found/i))
// the first-visit tour still walks the views
const fresh = await browser.newContext({ viewport: { width: 1280, height: 900 } })   // a first visit: no storage at all
const p2 = await fresh.newPage(); await p2.route('**/api/**', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{}' }))
await p2.goto(`${BASE}/`, { waitUntil: 'networkidle' })
const card = p2.locator('.tour-card[role="dialog"]')
await card.waitFor({ state: 'visible', timeout: 10000 }).catch(() => {})   // it starts after AUTO_START_DELAY_MS, once demo mode is known
const count = await card.locator('.tour-count').textContent().catch(() => null)
check('12 a first visit still opens the tour dialog, counting its steps', (await card.count()) === 1 && /^1 of \d+$/.test(count ?? ''), count ?? 'no tour card')
await p2.screenshot({ path: `${SHOTS}/03-first-visit-tour.png` })
// mobile
const m = await browser.newContext({ viewport: { width: 390, height: 844 } }); const mp = await m.newPage()
await mp.route('**/api/**', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{}' }))
await mp.goto(`${BASE}/`, { waitUntil: 'networkidle' }); await mp.evaluate(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} }); await mp.reload({ waitUntil: 'networkidle' })
await mp.keyboard.press('Escape').catch(() => {})
await mp.getByRole('button', { name: 'Toggle navigation' }).click()
await mp.waitForTimeout(300)
const vis = await mp.$$eval('nav[aria-label="Main navigation"] .nav-section-label, nav[aria-label="Main navigation"] .nav-heading-label', ls => ls.filter(l => l.getBoundingClientRect().width > 0).map(l => l.textContent.trim()))
check('13 390×844: the opened menu shows the new groups', ['The storefront', 'Explore', 'How it works', 'How we know'].every(x => vis.includes(x)), JSON.stringify(vis))
const sw = await mp.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
check('14 390×844: no horizontal page scroll', sw <= 0, `${sw}px`)
await mp.screenshot({ path: `${SHOTS}/04-mobile-menu.png` })
check('15 no 404 response while navigating (the favicon fix included)', notFound.length === 0, notFound.slice(0, 5).join(' '))
await browser.close()
const failed = results.filter(r => !r.ok).length
console.log(`\n${results.length - failed}/${results.length} passed`)
process.exit(failed ? 1 : 0)

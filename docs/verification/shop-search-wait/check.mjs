// What a shopper sees while the Shop searches, and what the page asks for: real Chrome against the built static frontend, every /api call stubbed.
// Run: CHROME_PATH=<chrome> PLAYWRIGHT_MODULE=<dir of playwright-core> node check.mjs http://127.0.0.1:<port> <shots dir>
// against `python3 -m http.server --bind 127.0.0.1 <port>` in frontend/out/ after `next build` (static export). Not in CI (needs a browser).
const { chromium } = await import(`${process.env.PLAYWRIGHT_MODULE}/index.mjs`)
const BASE = process.argv[2], SHOTS = process.argv[3]
const SEARCH_MS = 1200                 // long enough to look at the page while it waits
let failed = 0
const check = (name, ok, detail = '') => { failed += !ok; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`) }

const item = (sku, name) => ({ sku, name, brand: 'PetNord', pet_type: 'dog', category: 'treats', price_eur: 4, p: 0.2, reasons: [], why_explanation: null,
  features: [], avg_rating: 4, offer_pct: null, keeps_rule: false, p_if_new: null, measured_rank: null, adjustment: null, same_name_skus: [] })
const shopper = { key: 'paivi', customer_id: 'CUST-1', name: 'Anna', emoji: '🐹', story: 'A guinea pig household.' }
const query = (from) => ({ endpoint: '_recommend', body: { from, where: {}, limit: 1 } })
let gridFails = false, searchFails = false
const calls = []
const answers = {
  '/api/shop/shoppers': () => ({ shoppers: [shopper] }),
  '/api/shop/suggestions': () => ({ usual: [], next_for_pet: [], owned: {}, no_history: false, queries: [] }),
  '/api/shop/grid': (q) => gridFails ? null : ({ shopper, month: '2026-04', rule: null, cart: (q.get('cart') || '').split(',').filter(Boolean).map((s) => item(s, s)),
    items: [item('SKU-G', 'Grid product')], last_order_skus: [], last_query: query('grid_query'), rescored: false, state: '', identity: true, trust: false, recent: 'cart' }),
  '/api/shop/search': (q) => { if (searchFails) return null; const found = q.get('q') !== 'treat'
    return { query: q.get('q'), text_matched: found, items: found && q.get('q') !== 'against' ? [item('SKU-S', q.get('q') === 'slow' ? 'Slow product' : 'Found product')] : [], last_query: query('search_query') } },
  '/api/shop/product': () => null,
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true })
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } })
await context.addInitScript(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} })
const page = await context.newPage()
await page.route(/.*/, async (route) => {
  const url = new URL(route.request().url())
  if (url.origin !== new URL(BASE).origin) return route.abort()          // no analytics from a check
  if (!url.pathname.startsWith('/api/')) return route.continue()
  calls.push(url.pathname)
  const answer = answers[url.pathname]?.(url.searchParams)
  if (url.pathname === '/api/shop/search') await new Promise((r) => setTimeout(r, url.searchParams.get('q') === 'slow' ? 2.5 * SEARCH_MS : SEARCH_MS))
  return route.fulfill({ status: answer ? 200 : 503, contentType: 'application/json', body: JSON.stringify(answer ?? { error: 'stubbed' }) })
})
const asked = (path) => calls.filter((c) => c === path).length
const shows = (text) => page.getByText(text, { exact: false }).first().waitFor({ timeout: 4000 }).then(() => true, () => false)
const search = async (words) => { await page.getByLabel('Search the shop').fill(words); await page.getByLabel('Search the shop').press('Enter') }
const area = page.locator('.shop-layout > div').first()

await page.goto(`${BASE}/shop/`)
check('1 the grid loads once', await shows('Grid product') && asked('/api/shop/grid') === 1, `${asked('/api/shop/grid')} grid requests`)

await search('treats')
await page.waitForTimeout(300)
check('2 while it searches, cards hold the place of the results', await area.locator('.shop-grid .card').count() === 8)
check('3 while it searches, the button says so', await page.getByRole('button', { name: 'Searching…' }).count() === 1)
await page.screenshot({ path: `${SHOTS}/1-searching.png` })
check('4 the results replace them', await shows('Found product') && await area.locator('.shop-card-placeholder').count() === 0)
check('5 a search makes no grid request', asked('/api/shop/grid') === 1, `${asked('/api/shop/grid')} grid requests`)
check('6 the panel shows the search\'s query', (await page.locator('body').innerText()).includes('search_query'))
await page.screenshot({ path: `${SHOTS}/2-results.png` })

await search('treat')
check('7 nothing found: the page says so and what to try', await shows('Nothing found for') && await shows('Try a different word'))
check('8 nothing found: Picked for you is below it, without asking for it again', await shows('Picked for you') && await shows('Grid product') && asked('/api/shop/grid') === 1)
check('8b ...and the panel still shows the search that found nothing', (await page.locator('body').innerText()).includes('search_query'))
await page.screenshot({ path: `${SHOTS}/3-nothing-found.png` })

await page.getByRole('button', { name: 'Clear' }).click()
check('9 clearing brings the grid back without asking for it', await shows('Grid product') && asked('/api/shop/grid') === 1, `${asked('/api/shop/grid')} grid requests`)
check('10 ...and its query to the panel', await shows('grid_query') && !(await page.locator('body').innerText()).includes('search_query'))

await search('treats'); await shows('Found product')
await area.getByRole('button', { name: /cart|add/i }).first().click()
await page.waitForTimeout(500)
check('11 adding to the cart during a search asks for the grid again (it holds the cart)', asked('/api/shop/grid') === 2, `${asked('/api/shop/grid')} grid requests`)

gridFails = true
await page.goto(`${BASE}/shop/`)
check('12 a failed grid says so', await shows("Couldn't load the shop"))
gridFails = false
await search('treats')
check('13 a search after a failed grid asks for it again and shows its results', await shows('Found product'))

await page.goto(`${BASE}/shop/?q=treats`)
check('14 a link to a search opens it', await shows('Found product') && await shows('A guinea pig household.'))
searchFails = true
await search('hay')
check('15 a failed search says so, and shows no products as if it had found nothing', await shows("Couldn't search") && await page.getByText('Picked for you', { exact: true }).count() === 0)
searchFails = false
await page.getByRole('button', { name: 'Search', exact: true }).click()
check('16 pressing Search again with the same words asks again', await shows('Found product'))

// Trying to break it.
await search('slow'); await page.waitForTimeout(100); await search('treats')
await shows('Found product'); await page.waitForTimeout(2.5 * SEARCH_MS)
check('17 a slow answer to earlier words does not replace the later search', await page.getByText('Slow product').count() === 0 && await page.getByText('Found product').count() === 1)
await search('slow'); await page.waitForTimeout(100); await page.getByRole('button', { name: 'Clear' }).click(); await page.waitForTimeout(3 * SEARCH_MS)
check('18 Clear during a search: the grid stays, and its query is in the panel', await page.getByText('Grid product').count() === 1 && await page.getByText('Slow product').count() === 0
  && (await page.locator('body').innerText()).includes('grid_query') && await page.getByRole('button', { name: 'Search', exact: true }).count() === 1)
await search('treats'); await shows('Found product'); await page.goBack()
check('19 Back from a search shows the grid', await shows('Grid product'))
await page.goForward()
check('20 Forward shows the search again', await shows('Found product'))
await search('against')
check('21 words that name only products the shopper cannot be offered say so, in a readable message', await shows('none Anna can be offered') && await area.locator('.shop-search-message').count() === 1 && await shows('Grid product'))
await search('<img src=x onerror=alert(1)>&q=dog')
check('22 markup and & in the words are shown as typed', await shows('<img src=x onerror=alert(1)>&q=dog') && await area.locator('img[src="x"]').count() === 0)
await search('   ')
check('23 only spaces: no search, the grid', await shows('Grid product') && !new URL(page.url()).searchParams.has('q'))
await page.setViewportSize({ width: 390, height: 844 })
await search('treat' + 'x'.repeat(200))
await shows('Searching for')
await page.waitForTimeout(100)
const wide = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
check('24 a phone and a 205-letter word: nothing is wider than the screen while it searches', await wide() <= 0, `${await wide()} px`)
await page.goto(`${BASE}/shop/?q=treats`); await page.waitForTimeout(300)
const top = await area.locator('.shop-card-placeholder').first().boundingBox()
check('25 a phone: the first placeholder is on the first screen', !!top && top.y < 844, `${Math.round(top?.y ?? -1)} px from the top`)
await page.screenshot({ path: `${SHOTS}/4-phone-searching.png` })
await page.emulateMedia({ reducedMotion: 'reduce' })
await page.goto(`${BASE}/shop/?q=slow`); await page.waitForTimeout(300)
check('26 with reduced motion the placeholders do not move', await area.locator('.shop-card-placeholder').first().evaluate((e) => getComputedStyle(e).animationName) === 'none')
check('27 the message is announced', await area.getByRole('status').count() === 1)
await browser.close()
process.exit(failed ? 1 : 0)

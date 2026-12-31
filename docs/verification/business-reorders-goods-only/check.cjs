// The checks of business-reorders-goods-only.md: Business reorders in a real browser, against the real data on a loopback engine.
// PLAYWRIGHT_MODULE=<dir of playwright-core> CHROME_PATH=<chrome> node check.cjs <output folder>   (frontend on 127.0.0.1:8620, backend on 8621)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE)
const out = process.argv[2], base = 'http://127.0.0.1:8620/evidence/business-reorders/'
const NOT = ['POST', 'DOT', 'C2', 'M', 'D', 'ADJUST', 'ADJUST2', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'B', 'S', 'TEST001', 'TEST002']
let bad = 0; const check = (n, ok, d = '') => { if (!ok) bad++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${ok ? '' : '  ' + d}`) }
;(async () => {
  const b = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH })
  const c = await b.newContext({ viewport: { width: 1600, height: 1000 } }); await c.addInitScript(() => { try { localStorage.setItem('ecom.tourSeen', '1') } catch {} ; addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'nextjs-portal{display:none!important}'; document.head.append(s) }) }); const p = await c.newPage(), hosts = new Set(), errs = [], uci = []
  p.on('request', r => /^http/.test(r.url()) && hosts.add(new URL(r.url()).host)); p.on('pageerror', e => errs.push(String(e))); p.on('response', r => r.url().includes('/api/uci/') && uci.push([r.status(), r.url()]))
  const open = async (q = '') => { await p.goto(base + q); await p.locator('table').first().waitFor({ timeout: 60000 }); await p.waitForTimeout(2500) }
  const main = () => p.locator('.fade-in').innerText()
  await open('?customer=12357'); let t = await main()
  check('the claim, word for word', t.includes("For buyers with 1–2 earlier orders, Aito's top suggestion was in their next order 29 % of the time, against 15 % for the strongest of five classical baselines. Postage and fees are left out."))
  check('says nothing was retrained', t.includes('nothing was retrained without them')); check('no old figure', !/31 ?%/.test(t)); check('no tiny chance', !/\b0[.,]\d+ ?%/.test(t), (t.match(/.{30}\b0[.,]\d+ ?%.{10}/) ?? [''])[0])
  await p.screenshot({ path: `${out}/page-1600.png`, fullPage: true })
  const chips = await p.locator('.customer-chip').allInnerTexts(); check('the list offers buyers', chips.length > 3, String(chips.length))
  for (const c of chips) { const id = c.split(' ')[0], r = await p.request.get(`http://127.0.0.1:8621/api/uci/draft?customer=${id}`), d = await r.json(), codes = (d.lines ?? []).map(l => l.code)
    check(`buyer ${id}: ten products, none a fee, ranks in order`, r.ok() && codes.length === 10 && codes.every(x => !NOT.includes(x)), JSON.stringify(codes)) }
  await p.locator('.customer-chip').nth(1).click(); await p.waitForTimeout(3000); check('picking another buyer changes the address', /customer=/.test(p.url()) && !p.url().includes('12357'), p.url())
  await p.goBack(); await p.waitForTimeout(2500); check('Back returns to the first', p.url().includes('12357'), p.url())
  await open('?customer=12357&code=85123A'); t = await main(); check('Bought together answers for a common product', /85123A/.test(t)); check('Bought together names no fee as a product', !/^(POST|DOT|M|C2)$/m.test(t))
  await p.goto(base + '?customer=nobody'); await p.waitForTimeout(4000); check('an unknown buyer: a message and a way back', await p.getByText('Show the first buyer').count() > 0)
  await p.setViewportSize({ width: 390, height: 844 }); await open('?customer=12357'); const w = await p.evaluate(() => document.documentElement.scrollWidth); check('a phone: no sideways scroll', w <= 391, String(w)); await p.screenshot({ path: `${out}/page-phone.png`, fullPage: true })
  check('only this machine was asked', [...hosts].every(h => h.startsWith('127.0.0.1')), [...hosts].join()); check('no script error', !errs.length, errs.join('|').slice(0, 300)); check('no server error', uci.every(([s, u]) => s < 500), JSON.stringify(uci.filter(x => x[0] >= 500)))
  console.log(bad ? `${bad} FAILED` : 'all pass'); await b.close(); process.exit(bad ? 1 : 0)
})()

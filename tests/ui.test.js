// UI check for last good data: serves this folder, blocks or breaks feeds, checks the notice and Retry at 390 px.
// Needs Playwright with Chromium: node tests/ui.test.js
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html', '.json': 'application/json', '.js': 'text/javascript' };
const rules = {}; // file -> 'block' | 'broken'
const server = http.createServer((req, res) => {
  const f = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  if (rules[f] === 'block') { res.writeHead(503); return res.end('down'); }
  if (rules[f] === 'broken') { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end('{"updated": "x",'); }
  const full = path.join(root, f);
  if (!full.startsWith(root) || !fs.existsSync(full)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
});

let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) { pass++; console.log('PASS ' + name); } else { fail++; console.log('FAIL ' + name + (info ? ': ' + info : '')); } };

(async () => {
  await new Promise((r) => server.listen(0, r));
  const base = 'http://127.0.0.1:' + server.address().port + '/';
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  await ctx.route('https://api.github.com/**', (r) => r.abort());
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  let nav = 0;
  const open = async (tab) => { await page.goto(base + '?visit=' + (++nav) + '#' + tab); await page.waitForFunction(() => !document.querySelector('#main .empty') || !/Loading/.test(document.querySelector('#main').textContent), null, { timeout: 15000 }); };

  // 1. all feeds load: no notice, last good copies stored
  await open('today');
  check('live feeds show no notice', (await page.locator('.feedbar').count()) === 0);
  const cached = await page.evaluate(() => ['fdc', 'prog', 'course', 'refs'].filter((n) => { try { return !!JSON.parse(localStorage.getItem('feed_' + n)).at; } catch (e) { return false; } }));
  check('each feed keeps a last good copy', cached.length === 4, cached.join(','));

  // 2. daily content down with a cached copy: stale notice names the feed and the data date
  rules['fdc.json'] = 'block';
  await open('today');
  const bar = page.locator('[data-feedbar="fdc"]');
  check('stale notice shows for a failed feed', (await bar.count()) === 1);
  const txt = (await bar.count()) ? await bar.innerText() : '';
  check('notice names the feed and the date', /last good daily content/.test(txt) && /\d{4}/.test(txt), txt);
  check('today content still shows from the copy', (await page.locator('#main').innerText()).length > 200);
  const bw = await page.evaluate(() => document.documentElement.scrollWidth);
  check('no horizontal scroll at 390 px', bw <= 390, 'scrollWidth ' + bw);
  await page.screenshot({ path: path.join(require('os').tmpdir(), 'fde-stale-390.png') });

  // 3. references broken and no cached copy: error state with Retry, Retry recovers
  rules['fdc.json'] = undefined;
  await page.evaluate(() => localStorage.removeItem('feed_refs'));
  rules['references.json'] = 'broken';
  await open('refs');
  const err = page.locator('[data-feederr="refs"]');
  check('error state with Retry when no copy exists', (await err.count()) === 1 && (await err.locator('button[data-retry="refs"]').count()) === 1);
  const etxt = (await err.count()) ? await err.innerText() : '';
  check('error text is friendly (no stack or JSON message)', !/SyntaxError|Unexpected|at \w+ \(/.test(etxt), etxt);
  check('other tabs still work while one feed fails', await (async () => { await page.click('button[data-tab="today"]').catch(() => {}); return (await page.locator('#main').innerText()).length > 200; })());
  await open('refs');
  rules['references.json'] = undefined;
  await page.click('button[data-retry="refs"]');
  await page.waitForFunction(() => !document.querySelector('[data-feederr="refs"]'), null, { timeout: 10000 }).catch(() => {});
  check('Retry loads the feed again', (await page.locator('[data-feederr="refs"]').count()) === 0 && (await page.locator('[data-feedbar="refs"]').count()) === 0);
  check('no page errors', errors.length === 0, errors.join(' | '));

  await browser.close();
  server.close();
  console.log(JSON.stringify({ suite: 'ui', pass, fail }));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

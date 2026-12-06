// Feed freshness: each section shows how old its data is; data older than 36 hours carries a text "Stale" label.
// Needs Playwright with Chromium: node tests/fresh.test.js
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const H = 3600000, now = Date.now();
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, f), 'utf8'));
const FIX = {
  'fdc.json': Object.assign(read('fdc.json'), { updated: new Date(now - 2 * H).toISOString() }),
  'progress.json': Object.assign(read('progress.json'), { updated: new Date(now - 40 * H).toISOString() }),
  'references.json': Object.assign(read('references.json'), { updated: new Date(now - 72 * H).toISOString() }),
};
const server = http.createServer((req, res) => {
  const f = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  if (FIX[f]) { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify(FIX[f])); }
  const full = path.join(root, f);
  if (!full.startsWith(root) || !fs.existsSync(full)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : 'application/json' });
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
  await ctx.route('**/webhook/**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok":true}' }));
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  let nav = 0;
  const open = async (tab) => { await page.goto(base + '?f=' + (++nav) + '#' + tab); await page.waitForSelector('#main [data-fresh]', { timeout: 15000 }).catch(() => {}); };
  const line = async (n) => { const el = page.locator('#main [data-fresh="' + n + '"]'); return (await el.count()) ? { text: await el.first().innerText(), stale: await el.first().getAttribute('data-stale') } : null; };

  await open('today');
  let l = await line('fdc');
  check('today: shows the daily content age', !!l && /updated 2 hours ago/.test(l.text), l && l.text);
  check('today: fresh data has no stale label', !!l && !l.stale && !/Stale/.test(l.text));
  await open('weekly');
  l = await line('fdc');
  check('weekly: shows the daily content age', !!l && /updated/.test(l.text), l && l.text);
  await open('jobs');
  check('job market: shows the daily content age', !!(await line('fdc')));
  await open('refs');
  l = await line('refs');
  check('references: 3 day old data shows its age', !!l && /3 days ago/.test(l.text), l && l.text);
  check('references: older than 36 h is marked Stale in text', !!l && l.stale === '1' && /Stale: not updated for over 36 hours/.test(l.text), l && l.text);
  await open('skills');
  l = await line('prog');
  check('progress: 40 h old data is stale', !!l && l.stale === '1', l && l.text);
  await open('course');
  l = await line('course');
  check('course: shows its version (no time field)', !!l && /Course version \S+/.test(l.text), l && l.text);
  await open('refs');
  const ratio = await page.evaluate(() => {
    const e = document.querySelector('.fresh .stale'); if (!e) return 0;
    const rgb = (s) => s.match(/\d+/g).slice(0, 3).map(Number).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    const L = (a) => 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2];
    const a = L(rgb(getComputedStyle(e).color)), b = L(rgb(getComputedStyle(e).backgroundColor));
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  });
  check('stale label text contrast is at least 4.5:1', ratio >= 4.5, ratio.toFixed(2));
  const bw = await page.evaluate(() => document.documentElement.scrollWidth);
  check('no horizontal scroll at 390 px', bw <= 390, 'scrollWidth ' + bw);
  check('no page errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  server.close();
  console.log(JSON.stringify({ suite: 'fresh', pass, fail }));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

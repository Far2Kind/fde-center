// Empty states: every feed loads but holds no items. Each view must show a named, neutral empty state, never a blank
// container and never the red feed error. Needs Playwright with Chromium: node tests/empty.test.js
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const EMPTY = {
  'fdc.json': { updated: '2026-12-06T05:30:00Z', today: null, weekly: {}, archive: [] },
  'progress.json': { updated: '2026-12-06T05:30:00Z', levels: {}, level_history: [], reading_list: [] },
  'course.json': { title: 'FDE course', modules: [], lessons: [] },
  'references.json': { updated: '2026-12-06T05:30:00Z', items: [], sources: [], digests: [] },
};
const server = http.createServer((req, res) => {
  const f = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  if (EMPTY[f]) { res.writeHead(200, { 'Content-Type': 'application/json' }); return res.end(JSON.stringify(EMPTY[f])); }
  const full = path.join(root, f);
  if (!full.startsWith(root) || !fs.existsSync(full)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : 'application/octet-stream' });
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
  const VIEWS = [['today', 'today'], ['course', 'course'], ['insights', 'insights'], ['refs', 'refs'], ['quiz', 'quiz'], ['skills', 'skills'], ['jobs', 'jobs'], ['archive', 'archive']];
  for (const [tab, key] of VIEWS) {
    await page.goto(base + '?v=' + (++nav) + '#' + tab);
    await page.waitForSelector('#main [data-empty="' + key + '"]', { timeout: 15000 }).catch(() => {});
    const el = page.locator('#main [data-empty="' + key + '"]');
    const n = await el.count();
    const txt = n ? await el.first().innerText() : '';
    check(tab + ': named empty state', n >= 1 && txt.length > 20, txt);
    check(tab + ': no red feed error', (await page.locator('#main [data-feederr]').count()) === 0);
    const role = n ? await el.first().getAttribute('role') : '';
    check(tab + ': empty state is a status, not an alert', role === 'status', role);
    check(tab + ': no NaN shown', !/NaN/.test(await page.locator('#main').innerText()));
  }
  // empty differs visually from the error state
  const bg = await page.evaluate(() => { const d = document.querySelector('[data-empty]'); return d ? getComputedStyle(d).backgroundColor : ''; });
  check('empty state uses the neutral background, not the error red', bg && bg !== 'rgb(254, 242, 242)', bg);
  // filters with no match on a non-empty reference list
  const bw = await page.evaluate(() => document.documentElement.scrollWidth);
  check('no horizontal scroll at 390 px', bw <= 390, 'scrollWidth ' + bw);
  check('no page errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  server.close();
  console.log(JSON.stringify({ suite: 'empty', pass, fail }));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

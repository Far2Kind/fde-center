// Today done state: Today lists what is left until the quiz, one lesson step and one news item are done, then shows a
// "Day done" card and records the active day once through the outbox. Webhook intercepted. node tests/today.test.js
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const fdc = JSON.parse(fs.readFileSync(path.join(root, 'fdc.json'), 'utf8'));
const prog = JSON.parse(fs.readFileSync(path.join(root, 'progress.json'), 'utf8'));
prog.streak = Object.assign({}, prog.streak, { current: 4 });
const FIX = { 'fdc.json': fdc, 'progress.json': prog };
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
  let mode = 'ok';
  const got = [];
  await ctx.route('**/webhook/**', async (r) => {
    if (mode === 'down') return r.abort();
    const b = JSON.parse(r.request().postData() || '{}');
    got.push(...(b.events || []));
    return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok":true}' });
  });
  await ctx.route('https://example.invalid/**', (r) => r.fulfill({ status: 200, body: 'ok' }));
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  let nav = 0;
  const open = async () => { await page.goto(base + '?d=' + (++nav) + '#today'); await page.waitForSelector('#main [data-left], #main [data-daydone]', { timeout: 15000 }).catch(() => {}); };
  const t = fdc.today;
  const day = new Date().toISOString().slice(0, 10);
  await page.goto(base + '#today');
  await page.evaluate(() => localStorage.setItem('fde_token', JSON.stringify('tok')));

  // 1. nothing done: three steps left, no done card
  await open();
  check('nothing done: 3 steps listed', (await page.locator('#main [data-left="3"] li[data-step]').count()) === 3);
  check('nothing done: no done card', (await page.locator('#main [data-daydone]').count()) === 0);

  // 2. quiz answered and lesson done, news left: only news listed
  await page.evaluate(([date, qids, d]) => {
    const a = {}; qids.forEach((q) => { a[q] = { pick: 0, correct: true }; }); localStorage.setItem('quiz_' + date, JSON.stringify(a));
    localStorage.setItem('course_done', JSON.stringify({ 'x-lesson': { score: 1, date: d, synced: true } }));
  }, [t.date, (t.quiz || []).map((q) => q.qid), day]);
  await open();
  const items = await page.locator('#main [data-left] li[data-step]').evaluateAll((els) => els.map((e) => e.dataset.step));
  check('items left: only what remains is listed (news)', items.join(',') === 'news', items.join(','));
  check('items left: no done card and no active day sent', (await page.locator('#main [data-daydone]').count()) === 0 && !got.some((e) => e.type === 'active_day'));

  // 3. reviews due: one quiz answer missing keeps the review step open
  await page.evaluate(([date, qids]) => { const a = {}; qids.slice(1).forEach((q) => { a[q] = { pick: 0, correct: true }; }); localStorage.setItem('quiz_' + date, JSON.stringify(a)); localStorage.setItem('news_' + date, 'true'); }, [t.date, (t.quiz || []).map((q) => q.qid)]);
  await open();
  const rv = page.locator('#main li[data-step="review"]');
  check('reviews due: review step stays with 1 left', (await rv.count()) === 1 && /1 left/.test(await rv.innerText()));

  // 4. all done: done card with streak, plan behind a details, active day recorded once
  await page.evaluate(([date, qids]) => { const a = {}; qids.forEach((q) => { a[q] = { pick: 0, correct: true }; }); localStorage.setItem('quiz_' + date, JSON.stringify(a)); }, [t.date, (t.quiz || []).map((q) => q.qid)]);
  await open();
  const dd = page.locator('#main [data-daydone]');
  check('all done: Day done card shown', (await dd.count()) === 1 && /Day done/.test(await dd.innerText()));
  check('all done: streak shown', /4 day streak/.test(await dd.innerText()));
  check('all done: done card is a status', (await dd.getAttribute('role')) === 'status');
  check('all done: plan moves behind Show what I did', (await page.locator('#main details[data-didtoday]').count()) === 1);
  await page.waitForTimeout(400);
  check('all done: active day sent with today date', got.filter((e) => e.type === 'active_day' && e.date === t.date).length === 1, JSON.stringify(got));
  await open();
  await page.waitForTimeout(400);
  check('active day is sent only once', got.filter((e) => e.type === 'active_day').length === 1);

  // 5. offline: the active day goes to the outbox
  mode = 'down';
  await page.evaluate((date) => localStorage.removeItem('activeday_' + date), t.date);
  await open();
  await page.waitForTimeout(500);
  const ob = await page.evaluate(() => JSON.parse(localStorage.getItem('outbox') || '[]'));
  check('offline: active day kept in the outbox', ob.some((w) => (w.events || []).some((e) => e.type === 'active_day')), JSON.stringify(ob));
  mode = 'ok';

  // 6. reading a news item ticks the news step
  await page.evaluate((date) => { localStorage.removeItem('news_' + date); localStorage.setItem('outbox', '[]'); }, t.date);
  await open();
  check('news unread: news step listed', (await page.locator('#main li[data-step="news"]').count()) === 1);
  await page.evaluate(() => { const a = document.querySelector('#main a[data-news]'); a.removeAttribute('target'); a.href = 'https://example.invalid/'; a.addEventListener('click', (e) => e.preventDefault()); a.click(); });
  await page.waitForTimeout(300);
  check('news read: day done after one news click', (await page.locator('#main [data-daydone]').count()) === 1);

  const bw = await page.evaluate(() => document.documentElement.scrollWidth);
  check('no horizontal scroll at 390 px', bw <= 390, 'scrollWidth ' + bw);
  check('no page errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  server.close();
  console.log(JSON.stringify({ suite: 'today', pass, fail }));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

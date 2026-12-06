// Failed progress writes: kept on the device, shown in a notice, resent on Retry or the next load, never sent twice.
// Webhook calls are intercepted (no network). Needs Playwright with Chromium: node tests/outbox.test.js
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const f = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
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
  let mode = 'down';
  const got = [];
  await ctx.route('**/webhook/**', async (r) => {
    if (mode === 'down') return r.abort();
    if (mode === '500') return r.fulfill({ status: 500, body: 'err' });
    if (mode === '401') return r.fulfill({ status: 401, contentType: 'application/json', body: '{"ok":false}' });
    const b = JSON.parse(r.request().postData() || '{}');
    got.push(...(b.events || []));
    return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok":true}' });
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('dialog', (d) => d.dismiss());
  const open = async (tab) => { await page.goto(base + '?v=' + Date.now() + '#' + tab); await page.waitForFunction(() => !/Loading/.test((document.querySelector('#main') || {}).textContent || ''), null, { timeout: 15000 }); };
  const outboxLen = () => page.evaluate(() => (JSON.parse(localStorage.getItem('outbox') || '[]')).length);
  // a progress write from the UI: a skill rating on the Skill map (20 clicks = 20 writes)
  const AREAS = ['Customer & business', 'Coding', 'Data', 'LLM apps', 'Cloud & deployment', 'Security & governance', 'Delivery'];
  const rate = async (i) => { await page.click('button[data-rate="' + AREAS[i % 7] + '"][data-lv="' + ((i % 5) + 1) + '"]'); await page.waitForTimeout(30); };
  const key = (i) => AREAS[i % 7] + ':' + ((i % 5) + 1);

  await open('skills');
  await page.evaluate(() => localStorage.setItem('fde_token', JSON.stringify('tok-test')));

  // 1. webhook unreachable: 20 writes are kept, a notice names them, nothing is blocked
  for (let i = 0; i < 20; i++) await rate(i);
  check('20 failed writes kept on the device', (await outboxLen()) === 20, String(await outboxLen()));
  const bar = page.locator('[data-pending]');
  check('notice says updates were not saved', (await bar.count()) === 1 && /20 updates were not saved/.test(await bar.innerText()), (await bar.count()) ? await bar.innerText() : 'none');
  check('notice is a status with Retry, not a blocking dialog', (await bar.getAttribute('role')) === 'status' && (await page.locator('button[data-resend]').count()) === 1);
  check('the page still works (tabs switch)', await (async () => { await page.click('button[data-tab="course"]').catch(() => {}); return (await page.locator('#main').innerText()).length > 100; })());

  // 2. server error keeps them too
  mode = '500';
  await page.click('button[data-resend]');
  await page.waitForTimeout(300);
  check('a server error keeps the writes', (await outboxLen()) === 20);

  // 3. webhook back: Retry sends all 20 once, in order, and the notice clears
  mode = 'ok';
  await page.click('button[data-resend]');
  await page.waitForFunction(() => !document.querySelector('[data-pending]'), null, { timeout: 10000 }).catch(() => {});
  check('Retry resends all 20', got.length === 20, String(got.length));
  check('in the original order', got.map((e) => e.skill_area + ':' + e.level).join(',') === Array.from({ length: 20 }, (_, i) => key(i)).join(','));
  check('outbox is empty after a good retry', (await outboxLen()) === 0);
  check('notice is gone after a good retry', (await page.locator('[data-pending]').count()) === 0);

  // 4. rejected token: clear prompt to re-enter it, write kept
  mode = '401';
  await open('skills');
  await rate(20);
  const ab = page.locator('[data-pending="auth"]');
  check('rejected token shows a re-enter message', (await ab.count()) === 1 && /token/i.test(await ab.innerText()) && (await ab.locator('button[data-tab="reading"]').count()) === 1, (await ab.count()) ? await ab.innerText() : 'none');
  check('write kept while the token is rejected', (await outboxLen()) === 1);

  // 5. saving a working token sends the kept write
  mode = 'ok';
  await open('reading');
  await page.fill('#tok', 'tok-good');
  await page.click('#tokSave');
  await page.waitForTimeout(400);
  check('saving the token sends the kept write', (await outboxLen()) === 0 && got.length === 21, got.length + '/' + (await outboxLen()));
  check('auth notice clears after the token works', (await page.locator('[data-pending]').count()) === 0);

  // 6. kept writes are sent on the next load
  mode = 'down';
  await open('skills');
  await rate(21);
  check('write kept when offline', (await outboxLen()) === 1);
  mode = 'ok';
  await open('today');
  await page.waitForFunction(() => JSON.parse(localStorage.getItem('outbox') || '[]').length === 0, null, { timeout: 10000 }).catch(() => {});
  check('kept write sent on the next load', (await outboxLen()) === 0 && got.length === 22, String(got.length));

  // 7. scoring requests are not queued (the draft stays instead)
  mode = 'down';
  await open('today');
  const hasSc = (await page.locator('#scAns').count()) === 1;
  if (hasSc) { await page.fill('#scAns', 'my answer'); await page.click('#scSend'); await page.waitForTimeout(300); }
  check('scoring requests are not queued (draft kept)', !hasSc || ((await outboxLen()) === 0 && (await page.inputValue('#scAns').catch(() => 'my answer')) === 'my answer'));

  // 8. a lesson finished offline shows 'not saved yet' in the course path until the outbox sends it
  mode = 'down';
  await open('course');
  const lid = await page.evaluate(() => { const a = document.querySelector('.path a[data-open]'); return a ? a.dataset.open : ''; });
  await page.evaluate((id) => {
    const cd = JSON.parse(localStorage.getItem('course_done') || '{}'); cd[id] = { score: 1, date: '2026-12-06', synced: false }; localStorage.setItem('course_done', JSON.stringify(cd));
    localStorage.setItem('outbox', JSON.stringify([{ id: 'w1', at: '2026-12-06T00:00:00Z', label: 'Lesson', events: [{ type: 'lesson', lesson_id: id, status: 'done' }] }]));
  }, lid);
  await open('course');
  const lab = page.locator('[data-unsynced="' + lid + '"]');
  check('offline lesson shows a not saved yet label', !!lid && (await lab.count()) === 1 && /not saved yet/.test(await lab.innerText()));
  mode = 'ok';
  await open('course');
  await page.waitForFunction(() => JSON.parse(localStorage.getItem('outbox') || '[]').length === 0, null, { timeout: 10000 }).catch(() => {});
  await page.waitForTimeout(200);
  check('label clears once the outbox sends it', (await page.locator('[data-unsynced]').count()) === 0);
  check('lesson marked synced after the send', await page.evaluate((id) => JSON.parse(localStorage.getItem('course_done') || '{}')[id].synced === true, lid));

  const bw = await page.evaluate(() => document.documentElement.scrollWidth);
  check('no horizontal scroll at 390 px', bw <= 390, 'scrollWidth ' + bw);
  check('no page errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  server.close();
  console.log(JSON.stringify({ suite: 'outbox', pass, fail }));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

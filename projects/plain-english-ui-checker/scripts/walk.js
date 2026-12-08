// Walks the guided path in a real browser against BASE_URL; screenshots go to OUT_DIR.
const { chromium } = require('playwright');
const fs = require('node:fs');
const BASE = process.env.BASE_URL || 'http://127.0.0.1:8080';
const OUT = process.env.OUT_DIR || 'walk-out';
fs.mkdirSync(OUT, { recursive: true });
const problems = [];
const check = (c, m) => { if (!c) { problems.push(m); console.log('FAIL', m); } else console.log('ok  ', m); };

let lastRun = '';
async function finish(page, label) {
  await page.waitForFunction((prev) => document.querySelector('#status').dataset.run && document.querySelector('#status').dataset.run !== prev && /passed|failed|stopped/.test(document.querySelector('#status').textContent), lastRun, { timeout: 60000 });
  lastRun = await page.getAttribute('#status', 'data-run');
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/${label}.png`, fullPage: true });
  return page.textContent('#status');
}

(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'], executablePath: process.env.CHROMIUM_PATH || undefined });
  const page = await b.newPage({ viewport: { width: 1200, height: 900 } });
  const errs = [];
  page.on('pageerror', (e) => errs.push(String(e)));
  await page.goto(BASE + '/', { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.querySelector('#goaltext').textContent.length > 10);
  check((await page.locator('.tryit-b').count()) === 4, 'four guided buttons');

  const btn = (i) => page.locator('.tryit-b').nth(i);
  await btn(0).click();
  check((await finish(page, '1-cold-run')) === 'passed', 'cold run passes');
  check((await page.locator('#steps li').count()) === 3, 'three steps listed');
  check((await page.locator('#steps img').count()) === 3, 'a screenshot per step');
  check(/page reads: [1-9]/.test(await page.textContent('#metrics')), 'cold run read the page');

  await btn(1).click();
  check((await finish(page, '2-cached-run')) === 'passed', 'cached run passes');
  check(/Plan cache: hit/.test(await page.textContent('#runinfo')), 'reported as a cache hit');
  check(/page reads: 0/.test(await page.textContent('#metrics')) && /decisions: 0/.test(await page.textContent('#metrics')), 'cached run: 0 page reads, 0 decisions');

  await btn(2).click();
  check((await finish(page, '3-renamed-heal')) === 'passed', 'renamed page passes after healing');
  check(/renamed/.test(await page.textContent('#repairs')), 'repair logged (renamed)');

  await btn(3).click();
  check((await finish(page, '4-menu-replan')) === 'passed', 'menu page passes after replan');
  check(/replanned/.test(await page.textContent('#repairs')), 'repair logged (replanned)');

  await btn(1).click();
  await page.waitForFunction((prev) => document.querySelector('#status').dataset.run !== prev && /running|queued/.test(document.querySelector('#status').textContent), lastRun);
  await page.click('#pausebtn');
  await page.waitForFunction(() => document.querySelector('#status').textContent === 'paused', null, { timeout: 15000 });
  const n1 = await page.locator('#steps li').count();
  await page.waitForTimeout(1500);
  check((await page.locator('#steps li').count()) === n1, 'agent makes no progress while paused');
  await page.screenshot({ path: `${OUT}/5-paused.png`, fullPage: true });
  await page.click('#resumebtn');
  check((await finish(page, '6-resumed')) === 'passed', 'resumes and passes');

  await page.click('.tab[data-tab=cache]');
  await page.waitForSelector('#cachelist .panel');
  check(/repairs: [1-9]/.test(await page.textContent('#cachelist')), 'cache tab shows recorded repairs');
  await page.screenshot({ path: `${OUT}/7-cache.png`, fullPage: true });

  await page.click('.tab[data-tab=eval]');
  await page.click('#evalbtn');
  await page.waitForFunction(() => /Regression gate/.test(document.querySelector('#gate').textContent), null, { timeout: 180000 });
  check(/gate: PASS/.test(await page.textContent('#gate')), 'eval regression gate PASS');
  check((await page.textContent('#evaltbl')).includes('12/12'), 'eval table shows 12/12 with healing');
  await page.screenshot({ path: `${OUT}/8-eval.png`, fullPage: true });

  check(errs.length === 0, 'no page errors ' + errs.join(';'));
  await b.close();
  fs.writeFileSync(`${OUT}/walk.json`, JSON.stringify({ problems }, null, 1));
  console.log(problems.length ? `${problems.length} problem(s)` : 'WALK GREEN');
  process.exit(problems.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

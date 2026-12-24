// Walks the 3-minute tour and every view against a running instance.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';

const base = process.env.BASE || 'http://127.0.0.1:8080';
const views = ['review', 'files', 'prove/failover', 'cluster', 'terraform', 'sizing', 'traces', 'yours'];
const browser = await chromium.launch();
const errors = [];

async function open(width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  page.on('pageerror', e => errors.push(`${width}: ${e.message}`));
  await page.route(/cloudflareinsights|beacon/, r => r.abort());
  await page.goto(base);
  await page.getByRole('button', { name: 'Review the running cluster' }).waitFor();
  await page.locator('#verdict .verdict strong').waitFor({ timeout: 30_000 });
  await page.locator('#strip', { hasText: 'replicas linked' }).waitFor();
  return page;
}

async function noSideScroll(page, what) {
  const w = await page.evaluate(() => document.documentElement.scrollWidth);
  assert.equal(w, page.viewportSize().width, `${what} is ${w} px wide`);
}

async function says(page) {
  const parts = await page.evaluate(() => ['toast', 'lockbar', 'tour', 'labevents', 'v-prove'].map(id => `${id}: ${(document.getElementById(id)?.textContent || '').slice(0, 700)}`));
  return parts.join(' | ').replace(/\s+/g, ' ');
}

async function tour(width) {
  const page = await open(width);
  const verdict = page.locator('#verdict .verdict strong');
  await page.getByRole('button', { name: '3-minute tour' }).click();
  const expect = [
    // A run just before this one can leave a warning about recent evictions, never a failure.
    async () => {
      const found = await page.locator('#report .finding > summary').allInnerTexts();
      assert.notEqual(await verdict.textContent(), 'Not ready', found.filter(t => /^fail/i.test(t)).join(' | ').replace(/\s+/g, ' '));
    },
    async () => page.locator('#lockbar', { hasText: 'risky' }).waitFor(),
    async () => {
      assert.equal(await verdict.textContent(), 'Not ready');
      for (const id of ['FO1', 'MEM3', 'SK1']) assert.equal(await page.locator(`#f-${id} .pill`).textContent(), 'fail', id);
    },
    async () => page.locator('#prooftables', { hasText: 'allkeys-lru' }).waitFor(),
    async () => page.locator('#labevents', { hasText: 'checked healthy' }).waitFor(),
    async () => {
      // On a machine short of CPU a reading can be missing or one ordinary read can pass the 10 ms slow-log mark.
      // The review is right to say so; like a visitor, the test reviews again before it calls that a fault.
      for (let left = 3; ; left--) {
        const found = await page.locator('#report .finding > summary').allInnerTexts();
        const open = found.filter(t => /^(fail|warn|not checked)/i.test(t)).map(t => t.replace(/\s+/g, ' '));
        const said = await verdict.textContent();
        const slow = open.filter(t => /^warn/i.test(t)), onlySlow = slow.length === 1 && /slow commands/i.test(slow[0]);
        if (said === 'Ready' || (said === 'Ready with risks' && onlySlow)) break;
        if (!left) assert.equal(said, 'Ready', open.join(' | '));
        await page.waitForTimeout(5000);
        await page.locator('#review').click();
        await page.waitForTimeout(8000);
      }
    },
    async () => {
      await page.locator('#foolresult .fooled', { hasText: 'Not ready' }).waitFor();
      await page.locator('#foolresult', { hasText: 'did not answer' }).waitFor();
    },
    async () => {
      await page.locator('#planjoin .join', { hasText: 'allkeys-lru' }).waitFor();
      assert.equal(await page.locator('#planreport .verdict strong').textContent(), 'Not ready');
    },
    async () => page.locator('#acl', { hasText: '+slowlog|get' }).waitFor(),
  ];
  for (let i = 0; i < expect.length; i++) {
    // The server gives a proof 3 minutes and the repair after it one more. A refused step gives its button back.
    for (let left = 2; ; left--) {
      await page.locator('#tourdo').click();
      const ended = await page.locator('#tourdo:enabled').waitFor({ timeout: 250_000 }).then(() => true, () => false);
      if (ended && await page.locator('#tourdo[data-done="1"]').count()) break;
      if (!ended || !left) throw new Error(`tour step ${i + 1} at ${width}: ${ended ? 'refused' : 'no end after 250 s'}; the page says: ${await says(page)}`);
      await page.waitForTimeout(5000);
    }
    await expect[i]();
    await noSideScroll(page, `tour step ${i + 1} at ${width}`);
    console.log(`${width}px tour step ${i + 1} ok`);
    await page.locator('#tourdo').click();
  }
  await page.locator('#tour').waitFor({ state: 'hidden' });
  return page;
}

// The lab is shared: when another visitor holds it, a tour step says so and can be pressed again.
async function refused() {
  const page = await open(1360);
  await page.route('**/api/action/eviction', r => r.fulfill({ status: 409, json: { error: 'visitor-2 is running "Kill a primary". Watch it, or wait.', run: { title: 'Kill a primary', by: 'visitor-2' } } }));
  await page.getByRole('button', { name: '3-minute tour' }).click();
  for (let i = 0; i < 3; i++) await page.locator('#tournext').click();
  await page.locator('#tourdo').click();
  await page.locator('#toast', { hasText: 'visitor-2 is running' }).waitFor();
  await page.locator('#tourdo:enabled', { hasText: 'Run the proof' }).waitFor({ timeout: 5000 });
  await page.close();
  console.log('a refused tour step can be pressed again');
}
await refused();

for (const width of [1360, 390]) {
  const page = await tour(width);
  for (const v of views) {
    await page.goto(`${base}/#${v}`);
    await page.locator(`#v-${v.split('/')[0]}`).waitFor();
    if (v === 'review') {
      for (const [kind, said] of [['stale', 'Not proven ready'], ['names', 'Not proven ready'], ['encryption', 'Not ready']]) {
        // The server gives up after 20 s on a machine short of CPU and says so; a visitor would press again.
        for (let left = 2; ; left--) {
          await page.locator(`[data-fool="${kind}"]`).click();
          try { await page.locator('#foolresult .fooled strong', { hasText: said }).waitFor({ timeout: 30_000 }); break; }
          catch (e) { if (!left) throw new Error(`fool ${kind}: expected "${said}", the page says: ${await page.locator('#foolresult').innerText()}`); }
        }
        await noSideScroll(page, `fool ${kind} at ${width}`);
      }
      await page.locator('#review').click();
      await page.locator('#report .finding').first().waitFor();
      await page.locator('#f-FO1 summary').click();
    }
    if (v === 'terraform') await page.locator('#planreport .verdict').waitFor();
    if (v === 'sizing') await page.locator('#sizingout .verdict').waitFor();
    if (v === 'traces') {
      await page.locator('#sendtrace').click();
      await page.locator('#trace .span').first().waitFor();
    }
    if (v === 'cluster') await page.locator('#nodes tbody tr').first().waitFor();
    await noSideScroll(page, `${v} at ${width}`);
    console.log(`${width}px ${v} ok`);
  }
  await page.close();
}
await browser.close();
assert.deepEqual(errors, []);
console.log('tour and views pass');

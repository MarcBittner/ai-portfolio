// The page's headline must say what a plan or a change does to the cluster.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';

const base = process.env.BASE || 'http://127.0.0.1:8080';
const browser = await chromium.launch();
const failures = [];
async function step(name, f) {
  try { await f(); console.log(`${name} ok`); } catch (e) { failures.push(name); console.log(`${name} FAILED: ${e.message.split('\n').slice(0, 6).join(' ')}`); }
}

for (const width of [1360, 390]) {
  const page = await browser.newPage({ viewport: { width, height: 844 } });
  await page.route(/cloudflareinsights|beacon/, r => r.abort());
  const act = async kind => {
    await page.locator(`[data-action="${kind}"]:not([disabled])`).first().click();
    await page.locator('#labevents li', { hasText: kind === 'risky' ? 'Now run the review again' : 'checked healthy' }).waitFor({ timeout: 60_000 });
  };

  await page.goto(`${base}/#terraform`);
  for (const [plan, cls, said] of [
    ['replace-kms-key', 'fail', /destroys the replication group/],
    ['scale-out-add-shard', 'warn', /changes a running cluster/],
    ['risky-settings', 'fail', /allkeys-lru/],
    ['drift', 'fail', /not what the file says/],
    ['safe-add-replica', '', /what the file expects before this change/],
  ]) await step(`${width}px ${plan}`, async () => {
    await page.locator(`[data-plan="${plan}"]`).click();
    await page.locator('#planjoin .join', { hasText: `, ${plan}` }).waitFor({ timeout: 30_000 });
    assert.match(await page.locator('#planjoin .join strong').textContent(), said);
    if (cls) assert.ok(await page.locator(`#planjoin .join.${cls}`).count(), `headline is not ${cls}`);
    if (plan !== 'drift') assert.doesNotMatch(await page.locator('#planjoin').textContent(), /What is declared is what runs/);
  });

  await page.goto(`${base}/#review`);
  await page.locator('#verdict .verdict strong').waitFor({ timeout: 30_000 });
  await step(`${width}px Redis time first`, async () => {
    await page.locator('#strip', { hasText: 'replicas linked' }).waitFor();
    assert.match(await page.locator('#strip > div').nth(1).textContent(), /^Redis p99/);
  });
  await step(`${width}px not checked is counted one way`, async () =>
    assert.match(await page.locator('#verdict .unchecked summary').textContent(), /^\d+ checks? and \d+ parts? of checks/));
  await step(`${width}px no green verdict after the cluster changed`, async () => {
    await page.locator('#review').click();
    await page.locator('#review:not([disabled])').waitFor({ timeout: 30_000 });
    await act('risky');
    await page.locator('#stale:visible', { hasText: 'The cluster changed after this review.' }).waitFor({ timeout: 5000 });
    const [r, g, b] = await page.locator('#verdict .verdict strong').evaluate(e => getComputedStyle(e).color.match(/\d+/g).map(Number));
    assert.ok(Math.max(r, g, b) - Math.min(r, g, b) < 40, `the old verdict is still coloured: ${r},${g},${b}`);
    await page.locator('#stale button').click();
    await page.locator('#verdict .verdict strong', { hasText: 'Not ready' }).waitFor({ timeout: 30_000 });
    assert.equal(await page.locator('#stale').isVisible(), false);
  });
  await act('reset').catch(e => failures.push(`reset: ${e.message}`));
  await step(`${width}px encryption off is named`, async () => {
    // The server gives up after 20 s on a machine short of CPU and says so; a visitor would press again.
    for (let left = 2; ; left--) {
      await page.locator('[data-fool="encryption"]').click();
      try { await page.locator('#foolresult .fooled strong', { hasText: 'Not ready' }).waitFor({ timeout: 30_000 }); break; }
      catch (e) { if (!left) throw new Error(`the page says: ${await page.locator('#foolresult').innerText()} ${await page.locator('#toast').innerText()}`); }
    }
    assert.match(await page.locator('#foolresult .findings').innerText(), /encryption in transit off/);
  });
  await step(`${width}px sizing refuses an impossible shape`, async () => {
    await page.goto(`${base}/#sizing`);
    await page.locator('#sizingout .verdict').waitFor();
    await page.locator('[name="peak_rps"]').fill('999999999999');
    await page.locator('#sizingout', { hasText: '500 nodes' }).waitFor({ timeout: 5000 });
  });
  await step(`${width}px every page is in reach`, async () => {
    const off = await page.locator('nav a').evaluateAll((as, w) => as.filter(a => a.getBoundingClientRect().right > w).map(a => a.textContent), width);
    assert.deepEqual(off, []);
  });
  await step(`${width}px the verdict is on screen after Review`, async () => {
    await page.goto(`${base}/#review`);
    await page.locator('#verdict .verdict strong').waitFor({ timeout: 30_000 });
    await page.setViewportSize({ width, height: 640 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.locator('#review').click();
    await page.locator('#review:not([disabled])').waitFor({ timeout: 30_000 });
    await page.waitForTimeout(800);
    const box = await page.locator('#verdict .verdict strong').boundingBox();
    assert.ok(box.y >= 0 && box.y + box.height <= 640, `verdict at y=${Math.round(box.y)}`);
    await page.setViewportSize({ width, height: 844 });
  });
  await step(`${width}px a double press is not called another visitor`, async () => {
    await page.locator('#labevents').waitFor({ state: 'attached' });
    await page.evaluate(() => { const b = document.querySelector('.hero [data-action="risky"]'); b.click(); b.click(); });
    await page.waitForTimeout(1500);
    const said = (await page.locator('#toast:visible').allTextContents()).join('');
    await page.locator('#labevents li', { hasText: 'Now run the review again' }).waitFor({ timeout: 60_000 });
    await act('reset');
    assert.doesNotMatch(said, /visitor/);
  });
  await step(`${width}px sizing shows its values`, async () => {
    await page.goto(`${base}/#sizing`);
    await page.reload();
    const value = page.locator('#sizingout table').first().locator('tbody tr').first().locator('td', { hasText: 'GiB' }).last();
    await value.waitFor();
    const box = await value.boundingBox();
    assert.ok(box.x + box.width <= width, `value ends at x=${Math.round(box.x + box.width)}`);
  });
  await step(`${width}px footer links`, async () => {
    const hrefs = await page.locator('footer a').evaluateAll(as => as.map(a => a.href));
    for (const end of ['/projects/cache-readiness', '/docs/DESIGN.md', '/docs/INCIDENT-REVIEW.md']) assert.ok(hrefs.some(h => h.endsWith(end)), end);
  });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
  await page.close();
}
await browser.close();
assert.deepEqual(failures, []);

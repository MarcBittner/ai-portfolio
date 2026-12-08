import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { Deps, execute, newRun } from '../src/agent';
import { PlanCache } from '../src/cache';
import { GOALS, NEGATIVE } from '../src/goals';
import { createServer } from '../src/server';
import { Run, Variant } from '../src/types';

let app: ReturnType<typeof createServer>;
let port = 0;
let ok = true;

before(async () => {
  app = createServer(null);
  port = await app.listen(0, '127.0.0.1');
  try {
    const { getBrowser } = await import('../src/browser');
    await getBrowser();
  } catch {
    ok = false;
  }
});
after(async () => {
  await app.close();
});

const go = async (cache: PlanCache, goal: string, variant: Variant, useCache: boolean, heal: boolean, delayMs = 0): Promise<Run> => {
  const r = newRun('t' + Math.random().toString(36).slice(2, 7), { goal, variant, useCache, heal, planner: 'rules', delayMs, shots: false });
  const deps: Deps = { port, cache };
  await execute(r, deps);
  return r;
};

test('cold run passes every sample goal on the original page', async (t) => {
  if (!ok) return t.skip('no browser');
  for (const g of GOALS) {
    const r = await go(new PlanCache(null), g.text, 'original', true, true);
    assert.equal(r.status, 'passed', `${g.id}: ${r.steps.map((s) => s.note).join('|')}`);
    assert.ok(r.metrics.perceptions > 0 || g.id === 'x');
  }
});

test('second run is served from cache with no page reads or decisions', async (t) => {
  if (!ok) return t.skip('no browser');
  const cache = new PlanCache(null);
  const a = await go(cache, GOALS[0].text, 'original', true, true);
  const b = await go(cache, GOALS[0].text, 'original', true, true);
  assert.equal(b.cacheState, 'hit');
  assert.equal(b.status, 'passed');
  assert.equal(b.metrics.perceptions, 0);
  assert.equal(b.metrics.decisions, 0);
  assert.ok(a.metrics.decisions > 0);
  assert.equal(cache.get(GOALS[0].text)?.hits, 1);
});

for (const v of ['renamed', 'restructured', 'menu'] as Variant[]) {
  test(`changed page "${v}": replay without healing fails, with healing passes and logs the repair`, async (t) => {
    if (!ok) return t.skip('no browser');
    for (const g of GOALS) {
      const cache = new PlanCache(null);
      await go(cache, g.text, 'original', true, false);
      const off = await go(cache, g.text, v, true, false);
      if (!(v === 'menu' && g.id === 'search')) assert.equal(off.status, 'failed', `${g.id} should break without healing`);
      const on = await go(cache, g.text, v, true, true);
      assert.equal(on.status, 'passed', `${g.id}: ${on.steps.map((s) => s.note).join('|')}`);
      if (!(v === 'menu' && g.id === 'search')) assert.ok(on.repairs.length > 0, `${g.id} repairs`);
      const healedCache = cache.get(g.text)!;
      if (!(v === 'menu' && g.id === 'search')) assert.ok(healedCache.repairs.length > 0);
      const again = await go(cache, g.text, v, true, false);
      assert.equal(again.status, 'passed', 'healed plan is reused on the changed page');
      assert.equal(again.repairs.length, 0);
    }
  });
}

test('a wrong expectation fails with the page text in the note', async (t) => {
  if (!ok) return t.skip('no browser');
  const r = await go(new PlanCache(null), NEGATIVE.text, 'original', false, false);
  assert.equal(r.status, 'failed');
  assert.match(r.steps[r.steps.length - 1].note, /Total: \$12\.00/);
});

test('pause stops the agent between steps and resume continues', async (t) => {
  if (!ok) return t.skip('no browser');
  const r = newRun('pz', { goal: GOALS[0].text, variant: 'original', useCache: false, heal: false, planner: 'rules', delayMs: 150, shots: false });
  const p = execute(r, { port, cache: new PlanCache(null) });
  await new Promise((x) => setTimeout(x, 250));
  r.paused = true;
  await new Promise((x) => setTimeout(x, 700));
  assert.equal(r.status, 'paused');
  const n = r.steps.length;
  await new Promise((x) => setTimeout(x, 400));
  assert.equal(r.steps.length, n, 'no progress while paused');
  r.paused = false;
  await p;
  assert.equal(r.status, 'passed');
});

test('the browser cannot leave the bundled shop', async (t) => {
  if (!ok) return t.skip('no browser');
  const { openPage } = await import('../src/browser');
  const { page, ctx } = await openPage(port, 'original');
  const res = await page.evaluate(() => fetch('https://example.com/').then(() => 'reached', () => 'blocked'));
  assert.equal(res, 'blocked');
  await ctx.close();
});

test('http: health, config and a run through the API', async (t) => {
  if (!ok) return t.skip('no browser');
  const base = `http://127.0.0.1:${port}`;
  assert.deepEqual(await (await fetch(base + '/health')).json(), { ok: true });
  const cfg = (await (await fetch(base + '/api/config')).json()) as { goals: unknown[] };
  assert.equal(cfg.goals.length, 3);
  const start = (await (await fetch(base + '/api/run', { method: 'POST', body: JSON.stringify({ goal: GOALS[2].text, variant: 'original', delayMs: 0, fresh: true }) })).json()) as { id: string };
  let st = '';
  for (let i = 0; i < 60 && !['passed', 'failed'].includes(st); i++) {
    await new Promise((x) => setTimeout(x, 250));
    st = ((await (await fetch(`${base}/api/runs/${start.id}`)).json()) as { status: string }).status;
  }
  assert.equal(st, 'passed');
  const shot = await fetch(`${base}/api/runs/${start.id}/shot/0`);
  assert.equal(shot.headers.get('content-type'), 'image/jpeg');
});

test('a plan recorded with a menu step still works on the page without the menu', async (t) => {
  if (!ok) return t.skip('no browser');
  const cache = new PlanCache(null);
  await go(cache, GOALS[0].text, 'menu', true, true);
  assert.ok(cache.get(GOALS[0].text)!.steps.some((s) => s.opener));
  const r = await go(cache, GOALS[0].text, 'original', true, true);
  assert.equal(r.status, 'passed', r.steps.map((s) => s.note).join('|'));
  assert.deepEqual(r.repairs.map((x) => x.tier), ['replanned']);
});

test('signin submit step is not confused with the nav sign-in button after a selector change', async (t) => {
  if (!ok) return t.skip('no browser');
  const cache = new PlanCache(null);
  await go(cache, GOALS[1].text, 'original', true, false);
  const r = await go(cache, GOALS[1].text, 'restructured', true, true);
  assert.equal(r.status, 'passed', r.steps.map((s) => s.note).join('|'));
});

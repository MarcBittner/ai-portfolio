// Runs against a started demo (BASE). Kills the publishing process in each step, after that step's
// work is done and before Temporal has heard of it, and compares the end state with a calm run.
import assert from 'node:assert/strict';
import { test } from 'node:test';

const BASE = process.env.BASE ?? 'http://127.0.0.1:8080';
const call = async (path, body) => {
  const res = await fetch(BASE + path, body && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  return { status: res.status, body: await res.json() };
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const visitor = async () => (await call('/api/visit', {})).body.id;
const state = async (id) => (await call(`/api/v/${id}`)).body;
async function until(id, ok, ms = 90_000) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(100)) {
    const s = await state(id);
    if (ok(s)) return s;
  }
  throw new Error(`timed out: ${JSON.stringify((await state(id)).run.steps.map((x) => `${x.id}:${x.state}:${x.attempt}`))}`);
}
const finished = (id) => until(id, (s) => s.run && s.run.result !== 'running');
const end = (s) => ({ result: s.run.result, live: s.live, ...s.counts });
const STEPS = ['build', 'changeDatabase', 'startPreview', 'checkPreview', 'switchVisitors'];
let calm;

test('a calm run publishes version 2', async () => {
  const id = await visitor();
  assert.equal((await call(`/api/v/${id}/publish`, {})).status, 202);
  const s = await finished(id);
  calm = end(s);
  console.log('calm run      ', JSON.stringify(calm), 'attempts', s.run.steps.map((x) => x.attempt).join(','));
  assert.deepEqual({ result: calm.result, live: calm.live, migrations: calm.migrations, switches: calm.switches }, { result: 'published', live: 2, migrations: 1, switches: 1 });
});

for (const [i, step] of STEPS.entries()) {
  test(`killed in step ${i + 1} (${step}): same end state`, async () => {
    const id = await visitor();
    await call(`/api/v/${id}/publish`, {});
    await until(id, (s) => s.run?.steps[i].state === 'running' && s.run.steps[i].effectDone);
    assert.equal((await call(`/api/v/${id}/stop`, {})).body.killed, true);
    // In step 5 the work already done is the switch itself.
    assert.equal((await state(id)).live, i < 4 ? 1 : 2);
    const page = await (await fetch(`${BASE}/v/${id}/app/`)).text();
    if (i < 4) assert.match(page, /version 1/);
    const s = await finished(id);
    const x = s.run.steps[i];
    console.log(`killed in ${i + 1}   `, JSON.stringify(end(s)), `attempts ${s.run.steps.map((y) => y.attempt).join(',')} gone ${x.goneAt && new Date(x.goneAt).toISOString()} back ${x.backAt && new Date(x.backAt).toISOString()}`);
    assert.deepEqual(end(s), calm);
    assert.ok(x.attempt >= 2, 'the killed step was tried again');
    assert.deepEqual(s.run.steps.filter((_, j) => j !== i).map((y) => y.attempt), [1, 1, 1, 1]);
  });
}

test('a broken version 2 is not switched to', async () => {
  const id = await visitor();
  await call(`/api/v/${id}/publish`, { broken: true });
  const s = await finished(id);
  console.log('broken version', JSON.stringify(end(s)), '|', s.run.steps[3].note);
  assert.deepEqual([s.run.result, s.live, s.counts.switches, s.run.steps[3].state, s.run.steps[4].state], ['rejected', 1, 0, 'failed', 'todo']);
  assert.equal(s.counts.orders, 2);
});

test('the fourth visitor waits, and stopping one server leaves the others', async () => {
  const ids = [];
  for (let n = 0; n < 4; n++) ids.push(await visitor());
  const codes = [];
  for (const id of ids) codes.push((await call(`/api/v/${id}/publish`, {})).status);
  assert.deepEqual(codes, [202, 202, 202, 429]);
  await until(ids[0], (s) => s.run.steps[0].state === 'running');
  await call(`/api/v/${ids[0]}/stop`, {});
  assert.equal((await state(ids[1])).serverDown, false);
  for (const id of ids.slice(0, 3)) assert.equal((await finished(id)).run.result, 'published');
  assert.equal((await call(`/api/v/${ids[3]}/publish`, {})).status, 202);
  await finished(ids[3]);
  for (const id of ids) await call(`/api/v/${id}/reset`, {});
  assert.equal((await call(`/api/v/${ids[0]}`)).status, 404);
});

// The whole path against a real Postgres and a real worker process.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import type { AddressInfo } from 'node:net';
import { createApp } from '../src/app';
import { open } from '../src/db';
import { SAMPLES } from '../src/samples';

let base = '', app: Awaited<ReturnType<typeof createApp>>;
const db = open();
const [refund, merge] = SAMPLES;
const shipping = refund.drafts[0].source;
let n = 0;
const fresh = () => `test-${process.pid}-${Date.now()}-${++n}`;

before(async () => { app = await createApp(0); base = `http://127.0.0.1:${(app.getHttpServer().address() as AddressInfo).port}`; });
after(async () => { await db.query("delete from workspaces where ws like 'test-%'"); await db.pool.end(); await app.close(); });

async function call(ws: string, path: string, body?: unknown): Promise<{ status: number; body: any }> {
  const r = await fetch(base + path, { method: body === undefined ? 'GET' : 'POST', headers: { 'x-workspace': ws, 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, body: await r.json() };
}
async function settle(ws: string, id: string, status: string) {
  for (let i = 0; i < 150; i++) {
    const { body } = await call(ws, `/api/runs/${id}`);
    if (body.status === status) return body;
    await new Promise((r) => setTimeout(r, 40));
  }
  assert.fail(`${id} never became ${status}: ${JSON.stringify((await call(ws, `/api/runs/${id}`)).body)}`);
}
const openCard = (run: any) => run.cards.find((c: any) => c.status === 'open');
async function ship(ws: string, workflow: string, source: string, keep: string[] = []) {
  const check = await call(ws, `/api/workflows/${workflow}/check`, { source });
  assert.equal(check.status, 200, JSON.stringify(check.body));
  const out = await call(ws, `/api/workflows/${workflow}/deploy`, { source, token: check.body.token, keep });
  assert.equal(out.status, 200, JSON.stringify(out.body));
  return { check: check.body, out: out.body };
}

test('health answers', async () => { assert.equal((await fetch(base + '/health')).status, 200); });

test('the seeded runs get the verdicts worked out by hand, and the deploy carries them out', async () => {
  const ws = fresh();
  const { check, out } = await ship(ws, 'refund-request', shipping);
  assert.deepEqual(check.plans.map((p: any) => p.verdict), ['moves', 'asks_again', 'moves', 'asks_again', 'stays', 'asks_again', 'stays']);
  assert.deepEqual(check.options.carryOn, { repeated: 0, repeatedUsd: 0, unapproved: 2, skipped: 4, asked: 0, old: 0 });
  assert.deepEqual(out, { version: 4, moves: 2, asks_again: 3, stays: 2 });
  const asked = await settle(ws, 'RF-102', 'waiting');
  assert.equal(openCard(asked).question.action.input.amount, 62);
  assert.equal((await settle(ws, 'RF-105', 'waiting')).version, 3);
  const risky = await settle(ws, 'RF-104', 'waiting');
  assert.ok(risky.trace.some((t: any) => t.step === 'risk' && t.output.level === 'high'));
});

test('the old message is refused, the new one pays the new amount once', async () => {
  const ws = fresh();
  const old = openCard((await call(ws, '/api/runs/RF-102')).body);
  await ship(ws, 'refund-request', shipping);
  const refused = await call(ws, `/api/cards/${old.id}`, { approve: true });
  assert.equal(refused.status, 409);
  assert.match(refused.body.message, /70/);
  const now = openCard(await settle(ws, 'RF-102', 'waiting'));
  await call(ws, `/api/cards/${now.id}`, { approve: true });
  const done = await settle(ws, 'RF-102', 'done');
  assert.deepEqual(done.sent.filter((s: any) => s.tool === 'payments.refund').map((s: any) => s.input.amount), [62]);
});

test('a worker killed after the refund and before the note does not refund twice', async () => {
  const ws = fresh();
  const card = openCard((await call(ws, '/api/runs/RF-101')).body);
  await call(ws, `/api/cards/${card.id}`, { approve: true, kill_worker: true });
  const done = await settle(ws, 'RF-101', 'done');
  const sent = done.sent.filter((s: any) => s.tool === 'payments.refund');
  assert.equal(sent.length, 1);
  assert.equal(sent[0].calls, 2);
  assert.ok(done.trace.some((t: any) => t.type === 'note' && /died/.test(t.text)));
});

test('a run that stays finishes on its old version', async () => {
  const ws = fresh();
  await ship(ws, 'refund-request', shipping);
  const card = openCard((await call(ws, '/api/runs/RF-105')).body);
  await call(ws, `/api/cards/${card.id}`, { approve: true });
  const done = await settle(ws, 'RF-105', 'done');
  assert.equal(done.version, 3);
  assert.deepEqual(done.sent.map((s: any) => [s.tool, s.input.amount]), [['credits.issue', 10], ['payments.refund', 240], ['linear.comment', undefined]]);
});

test('two people press Approve at the same moment: one answer counts', async () => {
  const ws = fresh();
  const card = openCard((await call(ws, '/api/runs/RF-103')).body);
  const both = await Promise.all([1, 2, 3].map(() => call(ws, `/api/cards/${card.id}`, { approve: true })));
  assert.deepEqual(both.map((r) => r.status).sort(), [200, 409, 409]);
  assert.equal((await settle(ws, 'RF-103', 'done')).sent[0].calls, 1);
});

test('an answer between check and deploy stops the deploy', async () => {
  const ws = fresh();
  const check = await call(ws, '/api/workflows/refund-request/check', { source: shipping });
  const card = openCard((await call(ws, '/api/runs/RF-101')).body);
  await call(ws, `/api/cards/${card.id}`, { approve: false });
  const out = await call(ws, '/api/workflows/refund-request/deploy', { source: shipping, token: check.body.token });
  assert.equal(out.status, 409);
  assert.equal((await call(ws, '/api/state')).body.workflows[0].version, 3);
});

test('two deploys at once: one goes live', async () => {
  const ws = fresh();
  const check = await call(ws, '/api/workflows/refund-request/check', { source: shipping });
  const both = await Promise.all([1, 2].map(() => call(ws, '/api/workflows/refund-request/deploy', { source: shipping, token: check.body.token })));
  assert.deepEqual(both.map((r) => r.status).sort(), [200, 409]);
});

test('a run can be kept back by hand', async () => {
  const ws = fresh();
  const { out } = await ship(ws, 'refund-request', shipping, ['RF-102']);
  assert.deepEqual(out, { version: 4, moves: 2, asks_again: 2, stays: 3 });
  assert.equal((await call(ws, '/api/runs/RF-102')).body.version, 3);
});

test('an event starts one run, the same event again starts none', async () => {
  const ws = fresh();
  const e = { source: 'linear', event: 'issue.labeled', payload: { issue: 'SUP-900', label: 'refund', order: 'A-2008' } };
  const both = await Promise.all([call(ws, '/api/events', e), call(ws, '/api/events', e)]);
  assert.deepEqual(both.map((r) => r.body.duplicate).sort(), [false, true]);
  assert.equal(openCard(await settle(ws, both[0].body.run, 'waiting')).question.action.input.amount, 51);
  assert.equal((await call(ws, '/api/events', { ...e, payload: { label: 'bug' } })).status, 422);
  const bad = await call(ws, '/api/events', { ...e, payload: { issue: 'SUP-901', label: 'refund', order: 'nope' } });
  assert.match((await settle(ws, bad.body.run, 'failed')).error, /No order nope/);
});

test('the second workflow uses the same engine', async () => {
  const ws = fresh();
  const { check } = await ship(ws, 'dependency-merge', merge.drafts[0].source);
  assert.deepEqual(check.plans.map((p: any) => p.verdict), ['moves', 'asks_again', 'moves']);
  assert.equal(openCard(await settle(ws, 'DM-102', 'waiting')).question.ask, 'security');
});

test('visitors do not see each other, and a reset brings the sample back', async () => {
  const a = fresh(), b = fresh();
  await ship(a, 'refund-request', shipping);
  assert.equal((await call(b, '/api/state')).body.workflows[0].version, 3);
  await call(a, '/api/reset', {});
  assert.equal((await call(a, '/api/state')).body.workflows[0].version, 3);
});

test('wrong input is refused in words', async () => {
  const ws = fresh();
  for (const [path, body, status] of [
    ['/api/workflows/refund-request/check', { source: 'steps: [' }, 422],
    ['/api/workflows/refund-request/check', {}, 422],
    ['/api/workflows/refund-request/check', { source: refund.source }, 422],
    ['/api/workflows/refund-request/check', { source: merge.source }, 422],
    ['/api/workflows/nope/check', { source: refund.source }, 422],
    ['/api/workflows/refund-request/check', { source: 'x'.repeat(200000) }, 413],
    ['/api/cards/abc', { approve: true }, 422],
    ['/api/cards/999999999', { approve: true }, 404],
    ['/api/events', { source: 'linear' }, 422],
    ['/api/runs/RF-999', undefined, 404],
  ] as [string, unknown, number][]) {
    const r = await call(ws, path, body);
    assert.equal(r.status, status, `${path} ${JSON.stringify(r.body)}`);
    assert.ok(r.body.message.length > 10);
  }
  assert.equal((await fetch(base + '/api/state')).status, 422);
});

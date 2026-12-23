'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../src/app');

async function start(t) {
  const server = createApp({ retryDelayMs: 1 });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;
  return async (url, body) => {
    const response = await fetch(base + url, body === undefined ? {} : { method: 'POST', body: JSON.stringify(body) });
    return { status: response.status, body: await response.json() };
  };
}

const access = { staffId: 'RN-1042', system: 'records', role: 'nurse', reason: 'New nurse starting on ward 4' };

async function run(api, identity) {
  const made = await api('/api/requests', { ...access, identity });
  const number = made.body.requests[0].number;
  await api(`/api/requests/${number}/approve`, { who: 'supervisor' });
  const done = await api(`/api/requests/${number}/approve`, { who: 'security officer' });
  return done.body.requests[0];
}

test('access backlog item ranks first and votes re-rank', async (t) => {
  const api = await start(t);
  const before = (await api('/api/state')).body.backlog;
  assert.equal(before[0].id, 'access');
  assert.equal(before[0].hoursPerMonth, 130);
  let after;
  for (let i = 0; i < 50; i += 1) after = (await api('/api/backlog/offboard/vote', {})).body.backlog;
  assert.ok(after.find((b) => b.id === 'offboard').score > before.find((b) => b.id === 'offboard').score);
});

test('patient data needs the security officer, in order, before any call', async (t) => {
  const api = await start(t);
  const made = (await api('/api/requests', access)).body.requests[0];
  assert.deepEqual(made.approvals.map((a) => a.who), ['supervisor', 'security officer']);
  assert.equal((await api(`/api/requests/${made.number}/approve`, { who: 'security officer' })).status, 409);
  const half = (await api(`/api/requests/${made.number}/approve`, { who: 'supervisor' })).body.requests[0];
  assert.equal(half.calls.length, 0);
});

test('a reply that times out after saving creates one account, not two', async (t) => {
  const api = await start(t);
  const request = await run(api, 'timeout-after-save');
  assert.equal(request.state, 'Closed complete');
  assert.equal(request.accounts, 1);
  assert.deepEqual(request.calls.map((c) => c.status), [504, 200, 201]);
});

test('an outage stops after three tries and replays cleanly', async (t) => {
  const api = await start(t);
  const failed = await run(api, 'down');
  assert.equal(failed.state, 'Needs attention');
  assert.equal(failed.calls.length, 3);
  assert.match(failed.failure, /HTTP 503/);
  const replayed = (await api(`/api/requests/${failed.number}/replay`, {})).body.requests[0];
  assert.equal(replayed.state, 'Closed complete');
  assert.equal(replayed.accounts, 1);
});

test('two failures are retried without a person', async (t) => {
  const api = await start(t);
  const request = await run(api, 'fails-twice');
  assert.equal(request.state, 'Closed complete');
  assert.deepEqual(request.calls.map((c) => c.status), [503, 503, 201, 201]);
});

test('bad input is refused', async (t) => {
  const api = await start(t);
  assert.equal((await api('/api/requests', { ...access, staffId: 'x' })).status, 422);
  assert.equal((await api('/api/requests', { ...access, role: 'analyst' })).status, 422);
  assert.equal((await api('/api/nothing', {})).status, 404);
});

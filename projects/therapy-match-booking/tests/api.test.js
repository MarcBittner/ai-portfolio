import { after, before, beforeEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { createApp } from '../server/app.js';
import { eligibilityClient, normalize } from '../server/eligibility.js';
import { PROVIDERS } from '../server/data.js';
import { match } from '../server/matching.js';

let server;
let base;

before(async () => {
  server = createServer();
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const { port } = server.address();
  base = `http://127.0.0.1:${port}`;
  server.on('request', createApp({ port, backoffMs: 1 }));
});
after(() => { server.closeAllConnections(); server.close(); });
beforeEach(() => call('/api/reset', {}));

async function call(path, body, headers = {}) {
  const res = await fetch(base + path, body && {
    method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body),
  });
  return { status: res.status, body: await res.json() };
}

async function firstSlot(memberId = 'MBR-1001', state = 'NY', extra = {}) {
  const check = (await call('/api/eligibility', { memberId, state, ...extra })).body;
  const found = (await call('/api/matches', { checkId: check.id, concerns: ['Anxiety'] })).body;
  const provider = found.matches[0];
  return { check, booking: { checkId: check.id, providerId: provider.id, slotId: provider.slots[0].id } };
}

const book = (body, key) => call('/api/bookings', body, { 'idempotency-key': key });

test('only therapists licensed in the member state are offered', () => {
  for (const state of ['NY', 'TX', 'CA']) {
    const { matches, notLicensed } = match(PROVIDERS, { state, concerns: ['Anxiety', 'Depression', 'Grief'] }, new Set());
    assert.ok(matches.length);
    for (const m of matches) assert.ok(PROVIDERS.find((p) => p.id === m.id).states.includes(state));
    assert.equal(notLicensed, PROVIDERS.filter((p) => !p.states.includes(state)).length);
  }
});

test('language is required and preferred time ranks', () => {
  const spanish = match(PROVIDERS, { state: 'TX', concerns: ['Anxiety'], language: 'Spanish', time: 'evening' }, new Set());
  assert.ok(spanish.matches.every((m) => m.slots.every((s) => s.timeOfDay === 'evening')));
  assert.equal(match(PROVIDERS, { state: 'TX', concerns: ['Anxiety'], language: 'Mandarin' }, new Set()).matches.length, 0);
});

test('insurer fields are translated', () => {
  assert.deepEqual(normalize({ elig_cd: 'A', plan_nm: 'P', copay_cents: 2500, visits_rem: 2 }),
    { status: 'verified', planName: 'P', copay: 25, sessionsLeft: 2 });
  assert.equal(normalize({ elig_cd: 'A', plan_nm: 'P', copay_cents: 0, visits_rem: 0 }).status, 'not_covered');
});

test('an insurer outage is retried three times and does not block booking', async () => {
  const { check, booking } = await firstSlot('MBR-1001', 'NY', { simulateOutage: true });
  assert.equal(check.coverage.status, 'pending');
  const { calls } = (await call('/api/care-team')).body;
  assert.deepEqual(calls.map((c) => [c.attempt, c.result]), [[3, 503], [2, 503], [1, 503]]);
  const made = await book(booking, 'k-outage');
  assert.equal(made.status, 201);
  const verified = await call(`/api/bookings/${made.body.id}/verify`, {});
  assert.equal(verified.body.coverage.status, 'verified');
  assert.equal(verified.body.coverage.copay, 25);
});

test('a slow insurer times out', async () => {
  const slow = createServer(() => {});
  await new Promise((r) => slow.listen(0, '127.0.0.1', r));
  const log = [];
  const check = eligibilityClient({ baseUrl: `http://127.0.0.1:${slow.address().port}`, log: (e) => log.push(e), timeoutMs: 20, backoffMs: 1 });
  assert.deepEqual(await check('MBR-1001'), { status: 'pending' });
  assert.deepEqual(log.map((e) => e.result), ['timeout', 'timeout', 'timeout']);
  slow.closeAllConnections();
  slow.close();
});

test('an unknown member is not retried', async () => {
  const res = await call('/api/eligibility', { memberId: 'MBR-9999', state: 'NY' });
  assert.equal(res.status, 422);
  assert.equal((await call('/api/care-team')).body.calls.length, 1);
});

test('the same request twice makes one booking', async () => {
  const { booking } = await firstSlot();
  const first = await book(booking, 'k1');
  const again = await book(booking, 'k1');
  assert.equal(first.status, 201);
  assert.equal(again.status, 200);
  assert.equal(again.body.id, first.body.id);
  assert.equal((await call('/api/care-team')).body.bookings.length, 1);
  assert.equal((await book({ ...booking, slotId: 'other' }, 'k1')).status, 422);
});

test('a taken time is refused and leaves the matches', async () => {
  const { booking } = await firstSlot();
  await book(booking, 'a');
  assert.equal((await book(booking, 'b')).status, 409);
  const { booking: next } = await firstSlot();
  assert.notEqual(next.slotId, booking.slotId);
});

test('the server refuses a therapist not licensed in the state', async () => {
  const { booking } = await firstSlot();
  assert.equal((await book({ ...booking, providerId: 't4' }, 'k')).status, 422);
});

test('bad input names the field', async () => {
  const res = await call('/api/eligibility', { memberId: 'abc', state: 'NY' });
  assert.equal(res.status, 400);
  assert.equal(res.body.field, 'memberId');
  assert.equal((await call('/api/bookings', {})).body.field, 'Idempotency-Key');
});

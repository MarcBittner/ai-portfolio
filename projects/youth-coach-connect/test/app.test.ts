import assert from 'node:assert/strict';
import type { AddressInfo } from 'node:net';
import { after, before, test } from 'node:test';
import { createApp } from '../src/app';
import { deliver, Rejected, type Pending } from '../mobile/outbox';

const app = createApp('public');
let base = '';
before(async () => {
  await new Promise<void>((r) => app.listen(0, r));
  base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
after(() => app.close());

const post = (path: string, body: unknown, session: string, key = '') =>
  fetch(base + path, { method: 'POST', headers: { 'x-demo-session': session, 'idempotency-key': key }, body: JSON.stringify(body) });

const pending = (): Pending => ({ key: 'm1', body: { topic: 'Sleep', message: 'Awake at 3 again.' }, attempts: 0 });

test('a lost reply is retried and stored once', async () => {
  const result = await deliver(
    pending(),
    async (p) => {
      const res = await post('/api/requests', p.body, 's1', p.key);
      if (p.attempts === 1) throw new Error('reply lost');
      return res.json();
    },
    3,
    1,
  );
  assert.equal(result.state, 'delivered');
  const state = await (await fetch(`${base}/api/state`, { headers: { 'x-demo-session': 's1' } })).json();
  assert.equal(state.requests.length, 1);
  assert.equal(state.requests[0].attempts, 2);
});

test('a failing server leaves the message saved, a refusal does not retry', async () => {
  await post('/api/release', { release: '2.4.0' }, 's2');
  const res = await post('/api/requests', pending().body, 's2', 'm1');
  assert.equal(res.status, 500);
  const saved = await deliver(pending(), async () => Promise.reject(new Error('500')), 3, 1);
  assert.equal(saved.state === 'saved' && saved.pending.attempts, 3);
  const refused = await deliver(pending(), async () => Promise.reject(new Rejected('no')), 3, 1);
  assert.equal(refused.state, 'rejected');
});

test('visitors do not see each other', async () => {
  await post('/api/requests', pending().body, 's3', 'm1');
  const other = await (await fetch(`${base}/api/state`, { headers: { 'x-demo-session': 's4' } })).json();
  assert.equal(other.requests.length, 0);
});

test('bad input is a 400', async () => {
  assert.equal((await post('/api/requests', { topic: 'Sleep', message: '' }, 's5', 'k')).status, 400);
});

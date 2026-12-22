import assert from 'node:assert/strict';
import { join } from 'node:path';
import type { AddressInfo } from 'node:net';
import { after, before, beforeEach, test } from 'node:test';
import type { Pool } from 'pg';
import { Checkout } from '../src/checkout';
import { connect } from '../src/db';
import { server } from '../src/http';
import { sign } from '../src/domain';
import type { Fault, Order } from '../src/types';

const SECRET = 'test-secret';
let pool: Pool;
let checkout: Checkout;
let n = 0;

before(async () => {
  assert.ok(process.env.DATABASE_URL, 'DATABASE_URL must point at a throwaway PostgreSQL');
  pool = await connect(process.env.DATABASE_URL);
  checkout = new Checkout(pool, SECRET);
});
after(() => pool.end());
beforeEach(async () => {
  await checkout.reset();
  await checkout.recover('t');
});

async function order(id: string): Promise<Order> {
  const found = (await checkout.board()).orders.find((o) => o.id === id);
  assert.ok(found);
  return found;
}

async function ready(): Promise<string> {
  const id = `ord-test-${++n}-${Date.now()}`;
  await checkout.createOrder({ id, buyer: 'Test Driver', plate: 'ABC 1', carValue: 50000, claimFreeYears: 0, insurer: 'Harbour Mutual' }, 't');
  await checkout.checkIdentity(id, '880214145521', 't');
  return id;
}

async function policies(id: string): Promise<number> {
  return (await pool.query('SELECT count(*)::int AS n FROM sim_policies WHERE order_id = $1', [id])).rows[0].n;
}

async function pay(fault: Fault): Promise<string> {
  const id = await ready();
  await checkout.pay(id, fault, 't');
  return id;
}

test('a clean purchase ends covered, charged once, with one policy', async () => {
  const id = await pay('none');
  const o = await order(id);
  assert.equal(o.status, 'COVERED');
  assert.equal(o.chargedCents, o.premiumCents);
  assert.equal(await policies(id), 1);
  assert.equal((await checkout.board()).paidNotCovered, 0);
});

test('a double click on Pay and a repeated notice give one charge and one policy', async () => {
  const id = await ready();
  await Promise.all([checkout.pay(id, 'webhook_twice', 't'), checkout.pay(id, 'webhook_twice', 't')]);
  assert.equal((await order(id)).status, 'COVERED');
  assert.equal(await policies(id), 1);
  assert.equal((await order(id)).events.filter((e) => e.message.startsWith('Policy ')).length, 1);
});

test('a lost payment notice is found by recovery', async () => {
  const id = await pay('webhook_lost');
  assert.equal((await order(id)).status, 'ID_CHECKED');
  assert.equal((await checkout.board()).paidNotCovered, 1);
  await checkout.recover('t');
  assert.equal((await order(id)).status, 'COVERED');
});

test('an insurer timeout after issuing does not issue a second policy', async () => {
  const id = await pay('insurer_timeout');
  assert.equal((await order(id)).status, 'PAID');
  const held = (await pool.query('SELECT policy_no FROM sim_policies WHERE order_id = $1', [id])).rows[0].policy_no;
  await Promise.all([checkout.recover('a'), checkout.recover('b')]);
  const o = await order(id);
  assert.equal(o.status, 'COVERED');
  assert.equal(o.policyNo, held);
  assert.equal(await policies(id), 1);
});

test('an insurer that stays down ends in a full refund after three attempts', async () => {
  const id = await pay('insurer_down');
  await checkout.recover('t');
  await checkout.recover('t');
  const o = await order(id);
  assert.equal(o.status, 'REFUNDED');
  assert.equal(o.issueAttempts, 3);
  assert.equal(o.refundedCents, o.premiumCents);
  assert.equal(await policies(id), 0);
});

test('money is not taken before identity is checked, and the ID number is not stored', async () => {
  const id = `ord-test-review-${Date.now()}`;
  await checkout.createOrder({ id, buyer: 'Test Driver', plate: 'ABC 1', carValue: 50000, claimFreeYears: 0, insurer: 'Harbour Mutual' }, 't');
  await checkout.checkIdentity(id, '900101-10-0000', 't');
  await assert.rejects(checkout.pay(id, 'none', 't'), /Check identity/);
  assert.equal((await order(id)).chargedCents, 0);
  const stored = JSON.stringify((await pool.query('SELECT * FROM orders WHERE id = $1', [id])).rows[0]);
  assert.ok(!stored.includes('900101100000'));
});

test('the HTTP API refuses a forged webhook and a non-JSON post', async () => {
  const http = server(checkout, join(__dirname, '../public'));
  await new Promise<void>((done) => http.listen(0, done));
  const base = `http://127.0.0.1:${(http.address() as AddressInfo).port}`;
  try {
    const id = await ready();
    const body = JSON.stringify({ eventId: 'evt_x', orderId: id, amountCents: 1 });
    const post = (path: string, headers: Record<string, string>, data: string) => fetch(base + path, { method: 'POST', headers, body: data });
    const json = { 'content-type': 'application/json' };
    assert.equal((await post('/webhooks/payment', { ...json, 'x-signature': 'nope' }, body)).status, 401);
    assert.equal((await post('/webhooks/payment', { ...json, 'x-signature': sign(body, SECRET) }, body)).status, 409);
    assert.equal((await post('/api/reset', {}, 'x')).status, 415);
    assert.equal((await order(id)).status, 'ID_CHECKED');
    assert.match(await (await fetch(`${base}/metrics`)).text(), /checkout_invariant_broken/);
  } finally {
    http.close();
  }
});

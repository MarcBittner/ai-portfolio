import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { MongoClient } from 'mongodb';
import { createApp } from '../src/app.ts';
import { sign } from '../src/events.ts';
import { emptyAccount, type Account, type Safeguards } from '../src/handler.ts';
import { consume } from '../src/lambda.ts';
import { exactMinor, floatMinor } from '../src/money.ts';
import { replay, safeguards } from '../src/replay.ts';

const all: Safeguards = { idempotentWrites: true, holdEarlyReversals: true, exactAmounts: true, atomicSpend: true };
const client = new MongoClient(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017/gate_test');
const db = client.db();
const accounts = db.collection<Account>('accounts');
let base = '';
let close = () => {};

before(async () => {
  await db.dropDatabase();
  const app = await createApp(db, 'test-secret');
  await new Promise<void>((done) => {
    const server = app.listen(0, () => {
      base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
      close = () => server.close();
      done();
    });
  });
});
after(async () => {
  close();
  await client.close();
});

test('amounts: exact parsing keeps the penny that floating point loses', () => {
  assert.equal(exactMinor('19.99'), 1999);
  assert.equal(floatMinor('19.99'), 1998);
  assert.throws(() => exactMinor('1e3'));
});

test('a build with every safeguard passes all cases', async () => {
  const out = await replay(accounts, all);
  assert.deepEqual(out.results.map((r) => r.got), ['USD 250.00', 'EUR 0.00', 'GBP 19.99', 'USD 10.00']);
  assert.equal(out.ready, true);
});

test('removing one safeguard fails exactly its own case', async () => {
  const wrong = { idempotentWrites: 'USD 750.00', holdEarlyReversals: 'EUR 120.00', exactAmounts: 'GBP 19.98', atomicSpend: '-USD 30.00' };
  for (const [key, got] of Object.entries(wrong)) {
    const out = await replay(accounts, { ...all, [key]: false });
    assert.deepEqual(out.results.filter((r) => !r.pass).map((r) => [r.key, r.got]), [[key, got]]);
  }
});

test('the webhook rejects unsigned events and applies a signed one once', async () => {
  const body = JSON.stringify({ id: 'evt_1', type: 'deposit.settled', account: 'acct_ada', currency: 'USD', amount: '5.00', ref: 'dep_1' });
  const post = (signature: string) =>
    fetch(`${base}/v1/partner/events`, { method: 'POST', headers: { 'x-partner-signature': signature }, body });
  assert.equal((await post('nope')).status, 401);
  assert.equal(((await (await post(sign(body, 'test-secret'))).json()) as { outcome: string }).outcome, 'applied');
  assert.equal(((await (await post(sign(body, 'test-secret'))).json()) as { outcome: string }).outcome, 'duplicate');
  assert.equal((await accounts.findOne({ _id: 'acct_ada' }))!.balances.USD, 500);
});

test('the replay API records the decision', async () => {
  const res = await fetch(`${base}/api/replays`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' });
  assert.equal(((await res.json()) as { failed: number }).failed, 4);
  const runs = (await (await fetch(`${base}/api/replays`)).json()) as { ready: boolean }[];
  assert.equal(runs[0].ready, false);
  assert.deepEqual(safeguards({ atomicSpend: 'yes' }).atomicSpend, false);
});

test('the queue consumer returns only the failed messages for redelivery', async () => {
  await accounts.insertOne(emptyAccount('acct_queue'));
  const body = JSON.stringify({ id: 'evt_q', type: 'deposit.settled', account: 'acct_queue', currency: 'GBP', amount: '2.50', ref: 'dep_q' });
  const record = (messageId: string, signature: string) => ({ messageId, body, messageAttributes: { signature: { stringValue: signature } } });
  const out = await consume({ Records: [record('a', sign(body, 's')), record('b', 'forged')] }, accounts, 's', all);
  assert.deepEqual(out.batchItemFailures, [{ itemIdentifier: 'b' }]);
  assert.equal((await accounts.findOne({ _id: 'acct_queue' }))!.balances.GBP, 250);
});

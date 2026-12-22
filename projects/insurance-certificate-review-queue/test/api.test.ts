import assert from 'node:assert/strict';
import type { AddressInfo } from 'node:net';
import { after, before, test } from 'node:test';
import { app } from '../src/app.ts';
import { connect, seed } from '../src/store.ts';

const { client, db } = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', `certificate_review_test_${process.pid}`);
const server = app(db);
let url = '';

before(async () => {
  await seed(db);
  await new Promise<void>((done) => server.listen(0, done));
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}/graphql`;
});

after(async () => {
  server.close();
  await db.dropDatabase();
  await client.close();
});

async function gql(query: string) {
  const res = await fetch(url, { method: 'POST', body: JSON.stringify({ query }) });
  return (await res.json()) as { data: any; errors?: { message: string }[] };
}

const rows = async (filter: string, customer = 'harbor') =>
  (await gql(`{queue(customerId:"${customer}",filter:${filter}){waiting rows{id version problems startsOn status vendor{name}}}}`)).data.queue.rows;

test('the queue is ordered by start date and holds only this customer', async () => {
  const list = await rows('ALL');
  assert.equal(list.length, 24);
  assert.deepEqual(list.map((r: any) => r.startsOn), list.map((r: any) => r.startsOn).sort());
  assert.ok(list.every((r: any) => r.id.startsWith('harbor-') && r.vendor.name));
});

test("another customer's certificate is not found", async () => {
  const out = await gql('{submission(customerId:"ridgeline",id:"harbor-p1"){id}}');
  assert.equal(out.errors![0]!.message, 'Certificate not found.');
});

test('approving a failing certificate needs a written reason', async () => {
  const [bad] = await rows('PROBLEMS');
  const approve = (reason: string) => gql(`mutation{approve(customerId:"harbor",id:"${bad.id}",version:${bad.version},reason:"${reason}"){status history{text}}}`);
  assert.match((await approve('ok')).errors![0]!.message, /reason for the exception/);
  const done = await approve('Site manager accepts the lower limit for one day');
  assert.equal(done.data.approve.status, 'exception');
  assert.match(done.data.approve.history.at(-1).text, /lower limit/);
});

test('returning writes a correction request, and a second decision is refused', async () => {
  const [bad] = await rows('PROBLEMS');
  const back = await gql(`mutation{returnToBroker(customerId:"harbor",id:"${bad.id}",version:0){status correction}}`);
  assert.equal(back.data.returnToBroker.status, 'returned');
  assert.match(back.data.returnToBroker.correction, /^Please send a corrected certificate/);
  const again = await gql(`mutation{approve(customerId:"harbor",id:"${bad.id}",version:0,reason:"a second reviewer's reason"){status}}`);
  assert.match(again.errors![0]!.message, /already decided/);
  assert.ok((await rows('DECIDED')).some((r: any) => r.id === bad.id));
});

test('two reviewers at once: exactly one decision is recorded', async () => {
  const [clean] = await rows('CLEAN');
  const q = `mutation{approve(customerId:"harbor",id:"${clean.id}",version:0){status}}`;
  const out = await Promise.all([gql(q), gql(q)]);
  assert.equal(out.filter((o) => !o.errors).length, 1);
});

test('the index reads only the queue and vendor names load in one query', async () => {
  const { speed } = (await gql('{speed(customerId:"ridgeline"){plans{documentsRead rows} vendorLookups batchedQueries}}')).data;
  const [scan, indexed] = speed.plans;
  assert.equal(indexed.documentsRead, indexed.rows);
  assert.ok(scan.documentsRead > 6000);
  assert.equal(speed.vendorLookups, 24);
  assert.equal(speed.batchedQueries, 1);
});

test('one request cannot repeat an expensive field', async () => {
  const out = await gql('mutation{a:reset b:reset c:reset d:reset}');
  assert.match(out.errors![0]!.message, /Too many/);
});

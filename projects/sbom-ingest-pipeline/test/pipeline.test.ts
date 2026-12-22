import assert from 'node:assert/strict';
import { after, before, beforeEach, test } from 'node:test';
import { setTimeout as sleep } from 'node:timers/promises';
import { buildApp, exposure, pipelineStats } from '../src/app.js';
import { cycloneDx, PRODUCTS, syntheticSbom } from '../src/demo.js';
import { connect, enqueue, QueueFull, replay, type Store } from '../src/store.js';
import { runOnce } from '../src/worker.js';

let store: Store;
const [name, version, direct] = PRODUCTS[0]!;
const sample = cycloneDx(name, version, direct);
const parts = JSON.parse(sample).components.length as number;

before(async () => {
  store = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', 'sbom_test', { leaseMs: 30, retryMs: 1, queueLimit: 30 });
});
beforeEach(async () => {
  await Promise.all([store.jobs.deleteMany({}), store.components.deleteMany({}), store.products.deleteMany({}), store.advisories.deleteMany({})]);
});
after(async () => {
  await store.db.dropDatabase();
  await store.client.close();
});

const drain = async (owner = 'w1', from = store) => {
  while (await runOnce(from, owner));
};

test('the same upload twice is ingested once', async () => {
  const [a, b] = await Promise.all([enqueue(store, sample), enqueue(store, sample)]);
  assert.equal(Number(a.duplicate) + Number(b.duplicate), 1);
  await drain();
  assert.equal(await store.components.countDocuments(), parts);
});

test('two workers never take the same job', async () => {
  for (let i = 0; i < 20; i++) await enqueue(store, syntheticSbom(i, 10));
  const patient = { ...store, options: { ...store.options, leaseMs: 30_000 } };
  await Promise.all([drain('w1', patient), drain('w2', patient)]);
  const jobs = await store.jobs.find().toArray();
  assert.ok(jobs.every((j) => j.state === 'done' && j.attempts === 1));
  assert.equal(await store.components.countDocuments(), 200);
});

test('a job left half written by a dead worker is taken over without duplicates', async () => {
  await enqueue(store, sample, { fault: 'crash' });
  await runOnce(store, 'w1');
  assert.ok((await store.components.countDocuments()) < parts);
  assert.equal(await runOnce(store, 'w2'), false, 'lease still held');
  await sleep(40);
  await drain('w2');
  const job = (await store.jobs.findOne())!;
  assert.equal(job.state, 'done');
  assert.equal(job.attempts, 2);
  assert.equal(await store.components.countDocuments(), parts);
});

test('write errors retry, land in dead letter, and replay succeeds', async () => {
  const { id } = await enqueue(store, sample, { fault: 'db-errors' });
  for (let i = 0; i < 3; i++) {
    await sleep(10);
    await runOnce(store, 'w1');
  }
  assert.equal((await store.jobs.findOne())!.state, 'dead');
  assert.equal(await replay(store, id), true);
  await drain();
  assert.equal((await store.jobs.findOne())!.state, 'done');
});

test('a broken document goes straight to dead letter', async () => {
  await enqueue(store, '{"bomFormat":"CycloneDX"}');
  await drain();
  const job = (await store.jobs.findOne())!;
  assert.deepEqual([job.state, job.attempts], ['dead', 1]);
});

test('an older upload finishing late does not replace the newer one', async () => {
  await enqueue(store, cycloneDx(name, '1.0.0', direct), { fault: 'crash' });
  await runOnce(store, 'w1');
  await enqueue(store, cycloneDx(name, '2.0.0', direct));
  await runOnce(store, 'w2');
  await sleep(40);
  await drain('w2');
  assert.equal((await store.products.findOne({ _id: name }))!.version, '2.0.0');
  assert.equal(await store.components.countDocuments(), parts);
  assert.equal((await exposure(store, 'parsekit', '2.4.3')).length, 1);
});

test('a full queue pushes back with 429', async () => {
  const { app } = buildApp(store);
  for (let i = 0; i < 30; i++) await enqueue(store, syntheticSbom(1000 + i, 5));
  await assert.rejects(enqueue(store, sample), QueueFull);
  const res = await app.inject({ method: 'POST', url: '/api/sboms', headers: { 'content-type': 'application/json' }, payload: sample });
  assert.equal(res.statusCode, 429);
  assert.equal(res.headers['retry-after'], '2');
});

test('the API takes an SBOM and answers where a component ships', async () => {
  const { app } = buildApp(store);
  const res = await app.inject({ method: 'POST', url: '/api/sboms', headers: { 'content-type': 'application/json' }, payload: sample });
  assert.equal(res.statusCode, 202);
  await drain();
  const found = (await app.inject('/api/exposure?component=parsekit')).json();
  assert.deepEqual(found.hits[0].path, ['fleet-gateway', 'httpcore-lite', 'parsekit']);
  assert.equal((await pipelineStats(store)).done, 1);
  assert.match((await app.inject('/metrics')).body, /sbom_jobs\{state="done"\} 1/);
});

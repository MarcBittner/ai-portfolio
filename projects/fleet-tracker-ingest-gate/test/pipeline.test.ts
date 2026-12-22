import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { snapshot, start, type Pipeline } from "../src/pipeline.js";
import { migrate, open } from "../src/store.js";

const { DATABASE_URL, AMQP_URL } = process.env;
const skip = !DATABASE_URL || !AMQP_URL;
let pool: ReturnType<typeof open>;
let pipeline: Pipeline;

before(async () => {
  if (skip) return;
  pool = open(DATABASE_URL!);
  await migrate(pool);
  pipeline = await start(pool, AMQP_URL!, `test.${process.pid}`);
});
after(async () => {
  if (skip) return;
  await pipeline.close();
  await pool.end();
});

async function until(check: () => boolean) {
  for (let i = 0; i < 300 && !check(); i++) await new Promise((r) => setTimeout(r, 50));
  assert.ok(check(), JSON.stringify(pipeline.counts));
}

test("resends, late readings and bad data each take their own path", { skip }, async () => {
  await pipeline.reset();
  await pipeline.sendTraffic();
  await until(() => pipeline.counts.stored + pipeline.counts.late + pipeline.counts.duplicate + pipeline.counts.poisoned === 14);
  assert.deepEqual(
    [pipeline.counts.stored, pipeline.counts.duplicate, pipeline.counts.late, pipeline.counts.poisoned],
    [10, 2, 1, 1],
  );
});

test("a long database outage dead-letters events and replay recovers every one", { skip }, async () => {
  await pipeline.reset();
  pipeline.outage(6000);
  await pipeline.sendTraffic();
  await until(() => pipeline.counts.exhausted === 13);
  await new Promise((r) => setTimeout(r, 3500));
  assert.equal((await snapshot(pool, pipeline)).deadLetters.filter((d) => !d.poison).length, 13);
  assert.equal(await pipeline.replay(), 13);
  await until(() => pipeline.counts.stored + pipeline.counts.late === 11 && pipeline.counts.duplicate === 2);
});

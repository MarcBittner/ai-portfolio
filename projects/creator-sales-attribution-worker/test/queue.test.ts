import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, beforeEach, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { migrate, openPool, reset } from "../src/db.ts";
import { MAX_ATTEMPTS, claim, ingest, replayDead, settle } from "../src/queue.ts";
import { salesBatch } from "../src/sample.ts";
import { makeServer } from "../src/server.ts";

const pool = openPool();
const fast = { leaseMs: 100, backoffMs: 5 };
const sale = { type: "sale", eventId: "e1", orderId: "O1", campaign: "Autumn skincare", amountCents: 10000, code: "MAPLE10" };
const count = async (sql: string) => Number((await pool.query(sql)).rows[0].n);

async function drain() {
  for (let idle = 0; idle < 5; ) {
    const job = await claim(pool, "test", fast);
    if (job) {
      idle = 0;
      await settle(pool, job, fast);
    } else {
      idle++;
      await sleep(60);
    }
  }
}

before(() => migrate(pool));
beforeEach(() => reset(pool));
after(() => pool.end());

test("a repeated delivery is ignored", async () => {
  assert.equal((await ingest(pool, sale)).status, "queued");
  assert.equal((await ingest(pool, sale)).status, "duplicate");
  await drain();
  assert.equal(await count("select count(*) n from ledger"), 1);
});

test("a worker that dies before commit leaves no money, and the takeover pays once", async () => {
  await ingest(pool, sale);
  const job = (await claim(pool, "first", fast))!;
  await assert.rejects(settle(pool, job, fast, async () => { throw new Error("killed"); }));
  assert.equal(await count("select count(*) n from ledger"), 0);
  assert.equal(await claim(pool, "second", fast), null);
  await sleep(150);
  const again = (await claim(pool, "second", fast))!;
  assert.equal(again.attempts, 2);
  await settle(pool, again, fast);
  await settle(pool, job, fast);
  assert.equal(await count("select sum(cents) n from ledger"), 800);
});

test("two workers never claim the same job", async () => {
  await ingest(pool, sale);
  await ingest(pool, { ...sale, eventId: "e2", orderId: "O2" });
  const [a, b] = await Promise.all([claim(pool, "a"), claim(pool, "b")]);
  assert.notEqual(a?.id, b?.id);
});

test("a missing rate is set aside, then paid after a fix and replay", async () => {
  await ingest(pool, { ...sale, campaign: "Winter cookware", code: "KETTLE" });
  await drain();
  assert.equal(await count("select attempts n from jobs"), MAX_ATTEMPTS);
  assert.equal(await count("select count(*) n from jobs where state = 'dead'"), 1);
  await pool.query("insert into rates values ('Winter cookware', '@kettle.and.co', 1200)");
  assert.equal(await replayDead(pool), 1);
  await drain();
  assert.equal(await count("select sum(cents) n from ledger"), 1200);
});

test("a whole day settles with refunds netted and nothing paid twice", async () => {
  for (const e of salesBatch(1)) await ingest(pool, e);
  await drain();
  assert.equal(await count("select count(*) n from jobs where state in ('ready','running')"), 0);
  assert.equal(await count("select count(*) n from jobs where state = 'dead'"), 4);
  assert.equal(await count("select count(*) n from ledger where kind = 'reverse'"), 3);
  assert.equal(await count("select count(*) n from (select order_id from ledger where kind = 'reverse' group by order_id) r where (select sum(cents) from ledger l where l.order_id = r.order_id) <> 0"), 0);
});

test("the API accepts events and explains an order", async () => {
  const server = makeServer(pool).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.equal((await fetch(`${base}/api/events`, { method: "POST", body: JSON.stringify(sale) })).status, 202);
    assert.equal((await fetch(`${base}/api/events`, { method: "POST", body: "{" })).status, 400);
    await drain();
    const order = (await (await fetch(`${base}/api/orders/O1`)).json()) as { ledger: unknown[]; trace: unknown[] };
    assert.equal(order.ledger.length, 1);
    assert.equal(order.trace.length, 3);
  } finally {
    server.close();
  }
});

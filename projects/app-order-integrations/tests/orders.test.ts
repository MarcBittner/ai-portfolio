import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { buildApp } from "../src/app.js";
import { openDb } from "../src/db.js";
import { clientUpdate, snapshot } from "../src/report.js";

const pool = await openDb();
const { app, worker, outside } = buildApp(pool, {
  delays: { slow: 40, lost: 200 }, timeoutMs: 100, timing: { backoffMs: 5, maxBackoffMs: 20, pauseMs: 20, leaseMs: 300 },
});

before(async () => {
  await app.listen({ port: 0, host: "127.0.0.1" });
});
beforeEach(async () => {
  await pool.query("delete from orders");
  await pool.query("delete from outside_calls");
  outside.reset();
  worker.reset();
});
after(async () => {
  await app.close();
  await pool.end();
});

const order = { buyer: "Ava Ortiz", email: "ava@example.com", cents: 4500 };
const place = (headers: Record<string, string> = {}, payload: object = order) =>
  app.inject({ method: "POST", url: "/api/orders", payload, headers });
const state = () => snapshot(pool, outside.modes, (s) => worker.paused(s));

async function until(check: () => Promise<boolean>) {
  for (let i = 0; i < 300; i++) {
    await worker.tick();
    if (await check()) return;
    await sleep(10);
  }
  assert.fail("condition not reached");
}
const settled = async () => (await pool.query("select 1 from deliveries where state in ('waiting','sending')")).rowCount === 0;
const performed = async (action: string) =>
  (await pool.query("select count(*)::int as n from outside_calls where action = $1 and performed", [action])).rows[0].n;

test("an order is charged, emailed and pushed once", async () => {
  assert.equal((await place()).statusCode, 201);
  await until(settled);
  assert.deepEqual([await performed("charge"), await performed("ticket_email"), await performed("ticket_push")], [1, 1, 1]);
});

test("the same Idempotency-Key returns the same order; a different order under it is refused", async () => {
  const first = await place({ "idempotency-key": "k1" });
  const again = await place({ "idempotency-key": "k1" });
  assert.equal(again.statusCode, 200);
  assert.equal(again.json().id, first.json().id);
  assert.equal((await place({ "idempotency-key": "k1" }, { ...order, cents: 9900 })).statusCode, 409);
  assert.equal((await state()).totals.orders, 1);
});

test("bad input is refused at the API", async () => {
  assert.equal((await place({}, { ...order, cents: -1 })).statusCode, 400);
});

test("a lost reply is retried and the vendor does the work once", async () => {
  outside.modes.payments = "reply_lost";
  await place();
  await until(async () => (await state()).totals.repeats_ignored > 0);
  outside.modes.payments = "working";
  await until(settled);
  assert.equal(await performed("charge"), 1);
});

test("an email outage leaves checkout working and is delivered on recovery", async () => {
  outside.modes.email = "down";
  assert.equal((await place()).statusCode, 201);
  await until(async () => worker.paused("email"));
  assert.equal(await performed("ticket_push"), 1);
  assert.match(clientUpdate(await state()), /Ticket email service is not keeping up: 1 waiting/);
  outside.modes.email = "working";
  await until(settled);
  assert.equal(await performed("ticket_email"), 1);
});

test("a delivery left mid-send by a dead process is picked up again", async () => {
  await place();
  await pool.query("update deliveries set state = 'sending', next_at = clock_timestamp() + interval '100 ms'");
  await until(settled);
  assert.equal(await performed("charge"), 1);
});

test("a refused address waits for a fix instead of retrying", async () => {
  const id = (await place({}, { ...order, email: "eli@example,com" })).json().id;
  await until(settled);
  assert.equal((await state()).services[1].needsFix, 1);
  await app.inject({ method: "POST", url: `/api/orders/${id}/email`, payload: { email: "eli@example.com" } });
  await until(settled);
  assert.equal(await performed("ticket_email"), 1);
});

test("cancel before the charge takes no money; cancel after it refunds once", async () => {
  const early = (await place()).json().id;
  const res = await app.inject({ method: "POST", url: `/api/orders/${early}/cancel` });
  assert.equal(res.json().result, "not_charged");
  await until(settled);
  assert.equal(await performed("charge"), 0);

  const late = (await place()).json().id;
  await until(settled);
  await app.inject({ method: "POST", url: `/api/orders/${late}/cancel` });
  await app.inject({ method: "POST", url: `/api/orders/${late}/cancel` });
  await until(settled);
  assert.equal(await performed("refund"), 1);
});

test("cancel while the charge is in doubt still ends refunded", async () => {
  outside.modes.payments = "reply_lost";
  const id = (await place()).json().id;
  await until(async () => (await performed("charge")) === 1);
  await app.inject({ method: "POST", url: `/api/orders/${id}/cancel` });
  outside.modes.payments = "working";
  await until(settled);
  assert.deepEqual([await performed("charge"), await performed("refund"), await performed("ticket_email")], [1, 1, 0]);
});

test("calling vendors inside the request double charges on a lost reply", async () => {
  outside.modes.payments = "reply_lost";
  const res = await app.inject({ method: "POST", url: "/api/demo/buy", payload: { inline: true } });
  assert.match(res.json().failed, /payments: no reply/);
  await sleep(50);
  assert.equal((await state()).totals.charged_twice, 1);
});

test("visitors cannot call the vendor stand-ins", async () => {
  const res = await app.inject({ method: "POST", url: "/outside/payments", payload: {}, headers: { "x-forwarded-for": "203.0.113.9" } });
  assert.equal(res.statusCode, 403);
});

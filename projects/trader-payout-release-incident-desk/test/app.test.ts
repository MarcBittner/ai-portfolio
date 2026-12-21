import { test } from "node:test";
import assert from "node:assert/strict";
import { PayoutService, HttpError } from "../src/service.ts";

const AVERY = 1, BLAKE = 2, CASEY = 3;

test("payout is refused until onboarding is complete", async () => {
  const s = await PayoutService.create();
  await assert.rejects(s.requestPayout(CASEY, 1000, "k1"), (e: HttpError) => e.status === 409);
  await s.advance(CASEY);
  await s.advance(CASEY);
  await assert.rejects(s.requestPayout(CASEY, 1000, "k2"), (e: HttpError) => e.message === "insufficient balance");
});

test("same Idempotency-Key returns the same payout and posts one ledger pair", async () => {
  const s = await PayoutService.create();
  const a = await s.requestPayout(AVERY, 20_000, "k");
  const b = await s.requestPayout(AVERY, 20_000, "k");
  assert.equal(b.replay, true);
  assert.equal(a.payout.id, b.payout.id);
  assert.equal(await s.balance(AVERY), 80_000);
  await assert.rejects(s.requestPayout(AVERY, 30_000, "k"), (e: HttpError) => e.status === 422);
});

test("concurrent requests: safe path never overdraws, naive path does", async () => {
  const safe = await PayoutService.create();
  const rs = await safe.race(BLAKE, 10, 2000, "safe");
  assert.equal(rs.accepted, 2);
  assert.equal(rs.overdrawn, false);
  assert.equal(await safe.balance(BLAKE), 1000);

  const naive = await PayoutService.create();
  const rn = await naive.race(BLAKE, 10, 2000, "naive");
  assert.equal(rn.overdrawn, true);
});

test("outage: retries back off, then dead-letter; replay pays each payout once", async () => {
  const s = await PayoutService.create();
  const { payout } = await s.requestPayout(AVERY, 10_000, "k");
  s.setGateway("down");
  assert.deepEqual(await s.dispatch(), { delivered: 0, failed: 1, dead: 0 });
  assert.deepEqual(await s.dispatch(), { delivered: 0, failed: 0, dead: 0 });
  s.tick(60);
  await s.dispatch();
  s.tick(60);
  assert.deepEqual(await s.dispatch(), { delivered: 0, failed: 0, dead: 1 });
  assert.equal((await s.outbox())[0].payoutStatus, "stuck");
  s.setGateway("up");
  assert.deepEqual(await s.replayDead(), { requeued: 1 });
  assert.deepEqual(await s.dispatch(), { delivered: 1, failed: 0, dead: 0 });
  assert.equal(s.gatewayPaid.get(payout.id), 1);
});

test("lost acknowledgement: redelivery is absorbed by the gateway, invariants hold", async () => {
  const s = await PayoutService.create();
  await s.requestPayout(AVERY, 10_000, "k");
  s.setGateway("lost-ack");
  await s.dispatch();
  s.tick(60);
  assert.equal((await s.dispatch()).delivered, 1);
  assert.equal(s.gatewayDuplicates, 1);
  assert.ok((await s.checks()).every((c) => c.ok));
});

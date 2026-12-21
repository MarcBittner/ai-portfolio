import { test } from "node:test";
import assert from "node:assert/strict";
import { Register, OFFLINE_LIMIT_CENTS } from "../src/payments";

test("retrying the same key never charges twice", () => {
  const r = new Register();
  const a = r.charge("k1", "T-1001", 1000);
  const b = r.charge("k1", "T-1001", 1000);
  assert.equal(a.id, b.id);
  assert.equal(r.books().captures, 1);
  assert.equal(r.books().differenceCents, 0);
});

test("lost response: payment is unknown, reconcile finds the single capture, books agree", () => {
  const r = new Register();
  r.setMode("response_lost");
  const p = r.charge("k2", "T-1001", 0);
  assert.equal(p.status, "unknown");
  assert.throws(() => r.receipt(p.id), /no receipt/);
  r.charge("k2", "T-1001", 0);
  r.reconcile(p.id);
  assert.equal(p.status, "captured");
  assert.equal(r.books().captures, 1);
  assert.equal(r.books().differenceCents, 0);
});

test("network down: under the limit queues offline, over the limit charges nothing", () => {
  const r = new Register();
  r.setMode("network_down");
  const small = r.charge("k3", "T-1001", 0);
  assert.equal(small.status, "queued_offline");
  const big = r.charge("k4", "T-1002", 2000);
  assert.equal(big.status, "failed");
  assert.ok(big.cents > OFFLINE_LIMIT_CENTS);
  assert.equal(r.books().pending, 1);
  assert.equal(r.restoreNetwork().length, 1);
  assert.equal(small.status, "captured");
  assert.equal(r.books().differenceCents, 0);
});

test("device failure charges nothing and a later try with a new key works", () => {
  const r = new Register();
  r.setMode("device_failed");
  assert.equal(r.charge("k5", "T-1001", 500).status, "failed");
  assert.equal(r.books().captures, 0);
  r.setMode("ok");
  assert.equal(r.charge("k6", "T-1001", 500).status, "captured");
});

test("refunds are idempotent, capped at what is left, and include the tip", () => {
  const r = new Register();
  const p = r.charge("k7", "T-1001", 1000);
  r.refund(p.id, "r1", 4000);
  r.refund(p.id, "r1", 4000);
  assert.equal(p.refundedCents, 4000);
  assert.throws(() => r.refund(p.id, "r2", 7001), /more than what is left/);
  r.refund(p.id, "r2", 7000);
  assert.equal(r.receipt(p.id).netCents, 0);
  assert.equal(r.books().differenceCents, 0);
});

test("tip must be sane", () => {
  const r = new Register();
  assert.throws(() => r.charge("k8", "T-1001", -1), /tip/);
  assert.throws(() => r.charge("k9", "T-1001", 100000), /tip/);
  assert.throws(() => r.charge("", "T-1001", 0), /idempotency/);
});

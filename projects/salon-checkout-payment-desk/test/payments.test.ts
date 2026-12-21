import assert from "node:assert/strict";
import { test } from "node:test";
import { Checkout, PayError, total } from "../src/payments.js";

test("a dropped terminal reply never causes a second charge", () => {
  const co = new Checkout();
  assert.equal(co.charge("drop_after_approve", "k1").status, "unknown");
  assert.throws(() => co.charge("approve", "k2"), (e: unknown) => e instanceof PayError && e.code === 409);
  assert.equal(co.resolve().status, "captured");
  assert.deepEqual(co.reconcile(), { ours: total(co.ticket), theirs: total(co.ticket), balanced: true, unknown: 0 });
  assert.equal(co.processor.charges.size, 1);
});

test("retrying the same key after a drop is a lookup, not a new charge", () => {
  const co = new Checkout();
  co.charge("drop_after_approve", "k1");
  co.charge("approve", "k1");
  assert.equal(co.processor.charges.size, 1);
  assert.equal(co.ticket.payments.length, 1);
  assert.equal(co.reconcile().balanced, true);
});

test("an offline terminal charges nothing and the sale can be retried", () => {
  const co = new Checkout();
  assert.equal(co.charge("offline", "k1").status, "device_offline");
  assert.equal(co.processor.charges.size, 0);
  assert.equal(co.charge("approve", "k2").status, "captured");
});

test("a repeated approved key returns the first payment", () => {
  const co = new Checkout();
  const a = co.charge("approve", "k1");
  const b = co.charge("approve", "k1");
  assert.equal(a.id, b.id);
  assert.equal(co.processor.charges.size, 1);
});

test("tip is locked once a payment is sent", () => {
  const co = new Checkout();
  co.setTip(1000);
  co.charge("approve", "k1");
  assert.throws(() => co.setTip(2000), PayError);
});

test("refunds: same key is idempotent, over-refund and over-limit are refused", () => {
  const co = new Checkout();
  co.charge("approve", "k1");
  const r1 = co.refund(2800, "r1", false);
  assert.equal(co.refund(2800, "r1", false).id, r1.id);
  assert.throws(() => co.refund(2900, "r1", false), (e: unknown) => e instanceof PayError && e.code === 422);
  assert.throws(() => co.refund(total(co.ticket), "r2", false), (e: unknown) => e instanceof PayError && e.code === 422);
  assert.equal(co.reconcile().balanced, true);
});

test("a refund over $200 needs a manager", () => {
  const co = new Checkout();
  co.setTip(5000);
  co.charge("approve", "k1");
  assert.throws(() => co.refund(20100, "r1", false), (e: unknown) => e instanceof PayError && e.code === 403);
  co.refund(20100, "r1", true);
  assert.equal(co.reconcile().balanced, true);
});

test("receipt shows the refund as its own line and the net", () => {
  const co = new Checkout();
  co.charge("approve", "k1");
  co.refund(2800, "r1", false);
  const r = co.receipt();
  assert.match(r, /Refund re_\d+\s+-\$28\.00/);
  assert.match(r, /Net paid\s+\$\d+\.\d\d/);
});

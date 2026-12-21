import test from "node:test";
import assert from "node:assert/strict";
import { Ledger, LedgerError } from "../src/ledger";
import { Engine } from "../src/payments";
import { reconcile, providerFile } from "../src/recon";
import { quote, roundHalfEven } from "../src/fx";

test("unbalanced transaction is rejected", () => {
  const l = new Ledger();
  assert.throws(() => l.post("k", "m", [{ account: "a", currency: "USD", amount: 5 }, { account: "b", currency: "USD", amount: -4 }]), LedgerError);
});

test("same key and body replays, different body is rejected", () => {
  const l = new Ledger();
  const lines = [{ account: "a", currency: "USD" as const, amount: 5 }, { account: "b", currency: "USD" as const, amount: -5 }];
  assert.equal(l.post("k", "m", lines).replayed, false);
  assert.equal(l.post("k", "m", lines).replayed, true);
  assert.equal(l.all().length, 1);
  assert.throws(() => l.post("k", "m", [{ account: "a", currency: "USD", amount: 6 }, { account: "b", currency: "USD", amount: -6 }]));
});

test("half-even rounding", () => {
  assert.equal(roundHalfEven(2.5), 2);
  assert.equal(roundHalfEven(3.5), 4);
});

test("quote rounds to integer cents", () => {
  assert.ok(Number.isInteger(quote("THB", 12345).usdMinor));
});

test("retrying a payment never double-charges", () => {
  const e = new Engine();
  e.pay("k1", "ana", "cafe", "THB", 25000);
  const r = e.pay("k1", "ana", "cafe", "THB", 25000);
  assert.equal(r.replayed, true);
  assert.equal(e.payments.size, 1);
});

test("duplicate webhook posts once, early webhook is parked then applied in order", () => {
  const e = new Engine();
  const { payment } = e.pay("k2", "ana", "cafe", "THB", 25000);
  assert.equal(e.webhook({ eventId: "e2", paymentId: payment.id, seq: 3, type: "settled" }), "parked");
  assert.equal(payment.status, "authorized");
  e.webhook({ eventId: "e1", paymentId: payment.id, seq: 2, type: "authorized" });
  assert.equal(payment.status, "settled");
  assert.equal(e.webhook({ eventId: "e2", paymentId: payment.id, seq: 3, type: "settled" }), "duplicate");
  assert.equal(e.ledger.all().filter((t) => t.key.startsWith("settle:")).length, 1);
});

test("every currency sums to zero after settle and after failure", () => {
  const e = new Engine();
  const a = e.pay("a", "ana", "cafe", "THB", 25000).payment;
  const b = e.pay("b", "ana", "cafe", "BRL", 3000).payment;
  e.webhook({ eventId: "a1", paymentId: a.id, seq: 2, type: "authorized" });
  e.webhook({ eventId: "a2", paymentId: a.id, seq: 3, type: "settled" });
  e.webhook({ eventId: "b1", paymentId: b.id, seq: 2, type: "failed" });
  for (const v of Object.values(e.ledger.trialBalance())) assert.equal(v, 0);
  assert.equal(b.status, "failed");
});

test("reconciliation finds a changed amount and a ghost row", () => {
  const e = new Engine();
  const p = e.pay("r", "ana", "cafe", "THB", 25000).payment;
  e.webhook({ eventId: "r1", paymentId: p.id, seq: 2, type: "authorized" });
  e.webhook({ eventId: "r2", paymentId: p.id, seq: 3, type: "settled" });
  assert.equal(reconcile(e, providerFile(e, false)).breaks.length, 0);
  const kinds = reconcile(e, providerFile(e, true)).breaks.map((b) => b.kind).sort();
  assert.deepEqual(kinds, ["amount_mismatch", "missing_in_ledger"]);
});

test("insufficient balance is refused", () => {
  const e = new Engine();
  assert.throws(() => e.pay("big", "ana", "cafe", "THB", 99999999), LedgerError);
});

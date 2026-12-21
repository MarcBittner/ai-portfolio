import assert from "node:assert/strict";
import { test } from "node:test";
import { Desk, HttpError } from "../src/desk";
import { quote } from "../src/ledger";
import { assess } from "../src/kyc";
import { SAMPLES } from "../src/samples";
import { triage } from "../src/support";

const approved = () => {
  const d = new Desk();
  const r = d.onboard(SAMPLES[0].app);
  assert.equal(r.decision, "approve");
  return d;
};

test("each sample application gets its expected decision", () => {
  for (const s of SAMPLES) assert.equal(assess(s.app as any).decision, s.expect, s.label);
});

test("a minor is rejected even with no other signal", () => {
  assert.equal(assess({ ...(SAMPLES[0].app as any), birthYear: 2012 }).decision, "reject");
});

test("fx quote applies the spread against mid-market", () => {
  const q = quote("USD", "MYR", 10000);
  assert.ok(q.rate < q.mid);
  assert.equal(q.receivedMinor, Math.floor(10000 * q.rate));
});

test("same idempotency key never settles twice", () => {
  const d = approved();
  const body = { from: "USD", to: "EUR", amount: 100 };
  const a = d.pay("k1", body);
  const b = d.pay("k1", body);
  assert.equal(b.duplicate, true);
  assert.equal(b.payment.id, a.payment.id);
  assert.equal(d.account!.balance.USD, 1000000 - 10000);
});

test("overdraft is refused and balance is untouched", () => {
  const d = approved();
  d.pay("a", { from: "USD", to: "EUR", amount: 1900 });
  d.pay("b", { from: "USD", to: "EUR", amount: 1900 });
  d.pay("c", { from: "USD", to: "EUR", amount: 1200 });
  const before = d.account!.balance.USD;
  assert.throws(() => d.pay("d", { from: "EUR", to: "USD", amount: 99999 }), (e) => e instanceof HttpError && e.status === 422);
  assert.equal(d.account!.balance.USD, before);
});

test("large payment is held, then settles on approval", () => {
  const d = approved();
  const r: any = d.pay("big", { from: "USD", to: "SGD", amount: 3000 });
  assert.equal(r.payment.status, "held");
  assert.equal(d.account!.balance.USD, 1000000);
  d.decide(r.caseId, true);
  assert.equal(d.account!.balance.USD, 1000000 - 300000);
  assert.throws(() => d.decide(r.caseId, true), (e) => e instanceof HttpError && e.status === 409);
});

test("rejecting a held payment leaves the balance alone", () => {
  const d = approved();
  const r: any = d.pay("big", { from: "USD", to: "SGD", amount: 3000 });
  d.decide(r.caseId, false);
  assert.equal(d.account!.balance.USD, 1000000);
  assert.equal(d.payments[0].status, "rejected");
});

test("review applicant gets an account only after an analyst approves", () => {
  const d = new Desk();
  const r: any = d.onboard(SAMPLES[1].app);
  assert.equal(r.decision, "review");
  assert.equal(d.account, null);
  d.decide(r.caseId, true);
  assert.ok(d.account);
});

test("travel earns three times the points of a general payment", () => {
  const d = approved();
  const g: any = d.pay("g", { from: "USD", to: "USD", amount: 100, category: "general" });
  const t: any = d.pay("t", { from: "USD", to: "USD", amount: 100, category: "travel" });
  assert.equal(t.payment.points, g.payment.points * 3);
});

test("support: duplicate-charge claim is answered from the ledger", () => {
  const d = approved();
  d.pay("x1", { from: "USD", to: "EUR", amount: 50 });
  d.pay("x2", { from: "USD", to: "EUR", amount: 50 });
  const t = d.support("I was charged twice for my transfer");
  assert.equal(t.category, "duplicate-charge");
  assert.match(t.reply, /PAY-/);
  assert.equal(triage("my card was stolen", [], false).priority, "urgent");
});

import test from "node:test";
import assert from "node:assert/strict";
import { Ledger, LedgerError } from "../src/ledger.js";

const fresh = () => {
  const l = new Ledger();
  l.deposit("d1", "ana", 5000);
  return l;
};
const code = (fn) => {
  try {
    fn();
  } catch (e) {
    assert.ok(e instanceof LedgerError, String(e));
    return e.code;
  }
  return null;
};

test("a deposit moves money out of the house and the books reconcile", () => {
  const l = fresh();
  assert.equal(l.balance("ana"), 5000);
  assert.equal(l.balance("house"), -5000);
  assert.equal(l.reconcile().ok, true);
});

test("retrying the same key returns the first transfer and posts nothing new", () => {
  const l = fresh();
  const a = l.withdraw("w1", "ana", 1000);
  const b = l.withdraw("w1", "ana", 1000);
  assert.equal(b.replayed, true);
  assert.equal(b.id, a.id);
  assert.equal(l.balance("ana"), 4000);
});

test("the same key with a different amount is refused, not silently replayed", () => {
  const l = fresh();
  l.withdraw("w1", "ana", 1000);
  assert.equal(code(() => l.withdraw("w1", "ana", 2000)), "key_reuse");
  assert.equal(l.balance("ana"), 4000);
});

test("overdrawing is refused and leaves no partial entries behind", () => {
  const l = fresh();
  const before = l.history(100).length;
  assert.equal(code(() => l.withdraw("w1", "ana", 5001)), "insufficient_funds");
  assert.equal(l.history(100).length, before);
  assert.equal(l.balance("ana"), 5000);
});

test("an unknown account in one leg posts nothing", () => {
  const l = fresh();
  const before = l.history(100).length;
  assert.throws(() => l.post({ idemKey: "x", kind: "transfer", legs: [{ account: "ana", cents: -100 }, { account: "nobody", cents: 100 }] }));
  assert.equal(l.history(100).length, before);
  assert.equal(l.balance("ana"), 5000);
});

test("unbalanced and fractional legs are rejected", () => {
  const l = fresh();
  assert.equal(code(() => l.post({ idemKey: "u", kind: "x", legs: [{ account: "ana", cents: -100 }, { account: "house", cents: 99 }] })), "unbalanced");
  assert.equal(code(() => l.post({ idemKey: "f", kind: "x", legs: [{ account: "ana", cents: -0.5 }, { account: "house", cents: 0.5 }] })), "unbalanced");
});

test("a reversal adds opposite entries, keeps history, and works once", () => {
  const l = fresh();
  const t = l.transfer("t1", "ana", "ben", 1500);
  assert.equal(l.balance("ben"), 1500);
  l.reverse("r1", t.id);
  assert.equal(l.balance("ben"), 0);
  assert.equal(l.balance("ana"), 5000);
  assert.equal(l.history(100).length, 3);
  assert.equal(code(() => l.reverse("r2", t.id)), "already_reversed");
  assert.equal(l.reverse("r1", t.id).replayed, true);
});

test("a reversal that would overdraw the receiver is refused", () => {
  const l = fresh();
  const t = l.transfer("t1", "ana", "ben", 1500);
  l.withdraw("w1", "ben", 1000);
  assert.equal(code(() => l.reverse("r1", t.id)), "insufficient_funds");
});

test("a reversal cannot be reversed", () => {
  const l = fresh();
  const t = l.transfer("t1", "ana", "ben", 100);
  const r = l.reverse("r1", t.id);
  assert.equal(code(() => l.reverse("r2", r.id)), "not_reversible");
});

test("reconcile catches a hand-edited unbalanced entry", () => {
  const l = fresh();
  l.corrupt();
  const r = l.reconcile();
  assert.equal(r.ok, false);
  assert.equal(r.unbalanced.length, 1);
});

test("migrating down and up keeps every balance, and posting works on both versions", () => {
  const l = fresh();
  l.transfer("t1", "ana", "ben", 700);
  assert.equal(l.migrateTo(1), 1);
  assert.equal(l.balance("ben"), 700);
  l.transfer("t2", "ana", "ben", 100);
  assert.equal(l.migrateTo(2), 2);
  assert.equal(l.balance("ben"), 800);
  assert.equal(l.reconcile().ok, true);
});

test("many transfers in a row conserve total money", () => {
  const l = fresh();
  l.deposit("d2", "ben", 5000);
  for (let i = 0; i < 200; i++) {
    const [from, to] = i % 2 ? ["ana", "ben"] : ["ben", "ana"];
    try {
      l.transfer(`k${i}`, from, to, (i * 37) % 900 + 1);
    } catch (e) {
      assert.equal(e.code, "insufficient_funds");
    }
  }
  assert.equal(l.balance("ana") + l.balance("ben"), 10000);
  assert.equal(l.reconcile().ok, true);
});

import { test } from "node:test";
import assert from "node:assert/strict";
import { Ledger, walletOf } from "../src/ledger.ts";

const base = { player: "a", device: "d1", ts: 1000 };

test("a replayed idempotency key returns the first entry and moves no money", () => {
  const l = new Ledger();
  l.post({ ...base, kind: "deposit", amount: 100, idem: "k1" });
  const first = l.post({ ...base, kind: "redeem", amount: 60, idem: "r1" });
  const again = l.post({ ...base, kind: "redeem", amount: 60, idem: "r1" });
  assert.ok(first.ok && again.ok && again.replay && again.entry.id === first.entry.id);
  assert.equal(l.balance(walletOf("a")), 40);
  assert.equal(l.entries.length, 2);
});

test("a redemption above the balance is refused and writes nothing", () => {
  const l = new Ledger();
  l.post({ ...base, kind: "deposit", amount: 50, idem: "k1" });
  const r = l.post({ ...base, kind: "redeem", amount: 51, idem: "r1" });
  assert.deepEqual(r, { ok: false, reason: "insufficient_funds" });
  assert.equal(l.entries.length, 1);
});

test("every entry nets to zero and the books balance across accounts", () => {
  const l = new Ledger();
  l.post({ ...base, kind: "deposit", amount: 100, idem: "k1" });
  l.post({ ...base, kind: "play", amount: 10, win: 25, idem: "p1" });
  for (const e of l.entries) assert.equal(e.lines.reduce((s, x) => s + x.amount, 0), 0);
  assert.equal(l.balance(walletOf("a")), 115);
  assert.equal(l.balance("house") + l.balance("payments") + l.balance(walletOf("a")), 0);
});

test("editing one amount in an old entry breaks the chain at that entry", () => {
  const l = new Ledger();
  for (let i = 0; i < 5; i++) l.post({ ...base, kind: "deposit", amount: 10, idem: `k${i}` });
  assert.equal(l.verify().ok, true);
  l.entries[2].lines[0] = { ...l.entries[2].lines[0], amount: -11 };
  const v = l.verify();
  assert.equal(v.ok, false);
  if (!v.ok) assert.equal(v.brokenAt, 2);
});

test("deleting an entry breaks the chain at the next one", () => {
  const l = new Ledger();
  for (let i = 0; i < 4; i++) l.post({ ...base, kind: "deposit", amount: 10, idem: `k${i}` });
  l.entries.splice(1, 1);
  const v = l.verify();
  assert.ok(!v.ok);
});

import assert from "node:assert/strict";
import { test } from "node:test";
import { reconcile, classifyNote, noteKey } from "../src/reconcile";
import { scenarios } from "../src/scenarios";
import { RETRY_OFFSETS, masterQty, run, truthQty } from "../src/sim";
import { Pipeline } from "../src/pipeline";

const sc = (id: string) => scenarios().find((s) => s.id === id)!;
const kinds = (id: string) => {
  const w = run(sc(id));
  const v = new Map(w.notes.map((n) => [noteKey(n.channel, n.sku), classifyNote(n.text)]));
  return reconcile(w, v).map((f) => `${f.kind}:${f.sku}:${f.channel ?? ""}`).sort();
};

test("a clean day produces no findings and every channel matches the truth", () => {
  assert.deepEqual(kinds("clean-day"), []);
  const w = run(sc("clean-day"));
  for (const sku of Object.keys(w.scenario.initial)) assert.equal(masterQty(w, sku), truthQty(w.scenario, sku));
});

test("push retries on the fixed schedule and gives up after the budget", () => {
  const w = run(sc("flash-sale-rate-limit"));
  const refused = w.attempts.filter((a) => a.channel === "marketplace-b" && a.sku === "POSTER-A2" && a.status === "429");
  assert.ok(refused.length >= RETRY_OFFSETS.length);
  assert.deepEqual(kinds("flash-sale-rate-limit"), ["stale_push:POSTER-A2:marketplace-b"]);
});

test("a lost webhook and a duplicate are told apart and fold the downstream channel drift into one finding", () => {
  assert.deepEqual(kinds("lost-and-duplicate-webhooks"), ["double_applied:MUG-WHT-15:", "missed_order:TEE-BLK-M:"]);
});

test("overselling is escalated, never auto-repaired", () => {
  const p = new Pipeline();
  p.world = run(sc("oversold-last-unit"));
  const f = p.findings();
  assert.equal(f.length, 1);
  assert.equal(f[0].kind, "oversold");
  assert.equal(f[0].facts.short_by, 1);
  assert.throws(() => p.decide(f[0].id, true), /needs a person/);
});

test("note rules classify clear wording and abstain on unfamiliar wording", () => {
  assert.equal(classifyNote("Quantity edited manually by seller").cause, "manual_edit");
  assert.equal(classifyNote("now a bundle of 6").cause, "pack_size_mapping");
  assert.equal(classifyNote("sells by the carton").cause, "unknown");
});

test("approving a repair clears the drift; rejecting leaves it open", () => {
  const p = new Pipeline();
  p.world = run(sc("lost-and-duplicate-webhooks"));
  const [first, second] = p.findings();
  p.decide(first.id, false);
  assert.equal(p.findings().length, 2);
  p.decide(second.id, true);
  assert.equal(p.findings().length, 1);
  const snap = p.snapshot();
  assert.deepEqual(snap.findings.map((f) => f.status).sort(), ["rejected", "resolved"]);
});

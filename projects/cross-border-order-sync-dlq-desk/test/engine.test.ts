import assert from "node:assert/strict";
import { test } from "node:test";
import { backoff, MAX_ATTEMPTS, Platform, SAMPLE_ORDERS } from "../src/engine";

function loaded() {
  const p = new Platform();
  for (const o of SAMPLE_ORDERS) p.intake(o, `key-${o.id}`);
  return p;
}
const job = (p: Platform, orderId: string) => [...p.jobs.values()].find((j) => j.orderId === orderId)!;

test("a repeated webhook with the same idempotency key creates no second job", () => {
  const p = loaded();
  const again = p.intake(SAMPLE_ORDERS[0], "key-SO-1001");
  assert.equal(again.duplicate, true);
  assert.equal(p.jobs.size, 5);
  assert.equal(p.webhookDuplicates, 1);
});

test("a 503 is retried with doubling delay and then booked", () => {
  const p = loaded();
  p.drain();
  const j = job(p, "SO-1002");
  assert.equal(j.state, "done");
  assert.equal(j.attempts, 3);
  const retries = p.attempts.filter((a) => a.jobId === j.id && a.outcome === "retry");
  assert.equal(retries.length, 2);
  assert.equal(backoff(2), 2 * backoff(1));
});

test("a timeout after the carrier booked does not double-book on retry", () => {
  const p = loaded();
  p.drain();
  const j = job(p, "SO-1003");
  assert.equal(j.state, "done");
  assert.equal(j.attempts, 2);
  assert.equal(p.snapshot().counters.carrierDuplicatesPrevented, 1);
});

test("an endpoint that never recovers is dead-lettered after the attempt limit", () => {
  const p = loaded();
  p.drain();
  const j = job(p, "SO-1004");
  assert.equal(j.state, "dead");
  assert.equal(j.attempts, MAX_ATTEMPTS);
});

test("a validation error skips the retries and replay with a corrected HS code succeeds", () => {
  const p = loaded();
  p.drain();
  const j = job(p, "SO-1005");
  assert.equal(j.state, "dead");
  assert.equal(j.attempts, 1);
  assert.throws(() => p.replay("J-1"), /dead-lettered/);
  p.replay(j.id, "6109.10");
  p.drain();
  assert.equal(j.state, "done");
});

test("tracking: duplicate events are ignored and a late event does not regress status", () => {
  const p = loaded();
  p.trackingEvent("SO-1001", { eventId: "e2", seq: 2, status: "in_transit", at: "" });
  const dup = p.trackingEvent("SO-1001", { eventId: "e2", seq: 2, status: "in_transit", at: "" });
  assert.equal(dup.applied, false);
  p.trackingEvent("SO-1001", { eventId: "e3", seq: 3, status: "delivered", at: "" });
  const late = p.trackingEvent("SO-1001", { eventId: "e1", seq: 1, status: "picked_up", at: "" });
  assert.equal(late.applied, true);
  const doc = p.tracking.get("SO-1001")!;
  assert.equal(doc.status, "delivered");
  assert.deepEqual(doc.events.map((e) => e.seq), [1, 2, 3]);
  assert.equal(p.rollup().filter((r) => r.status === "in_transit")[0].events, 1);
});

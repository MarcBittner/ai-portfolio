import assert from "node:assert/strict";
import { test } from "node:test";
import { Platform } from "../src/platform.ts";

const fresh = () => { let t = 0; const p = new Platform(() => t); return { p, tick: (ms: number) => { t += ms; } }; };

test("scrambled and duplicate events converge to the source and apply each change once", () => {
  const { p } = fresh();
  p.edit("acme-p1", { consent: { email: false, sms: false } });
  p.edit("acme-p1", { consent: { email: true, sms: false } });
  p.edit("acme-p1", { consent: { email: false, sms: false } });
  const r = p.deliverStream("scrambled");
  assert.equal(r.applied, 1);
  assert.ok(r.stale + r.duplicate >= 3);
  assert.equal(p.drift().length, 0);
  assert.equal(p.replica.get("acme-p1")!.consent.email, false);
});

test("a dropped event leaves drift that only reconcile repairs", () => {
  const { p } = fresh();
  p.edit("acme-p1", { consent: { email: false, sms: false } });
  p.edit("acme-p2", { consent: { email: false, sms: true } });
  p.deliverStream("dropped");
  assert.equal(p.drift().length, 1);
  assert.deepEqual(p.reconcile(), { repaired: 1, remaining: 0 });
});

test("revoked consent in the source does not block until applied, then blocks", () => {
  const { p } = fresh();
  p.edit("acme-p1", { consent: { email: false, sms: false } });
  assert.equal(p.send("acme", "acme-p1", "email", "a").status, 202);
  p.deliverStream("ordered");
  assert.equal(p.send("acme", "acme-p1", "email", "b").status, 403);
});

test("unknown consent and unknown person fail closed", () => {
  const { p } = fresh();
  assert.match((p.gate("acme-p6", "sms") as { reason: string }).reason, /fail closed/);
  assert.equal(p.send("acme", "ghost", "email", "x").status, 403);
});

test("sms is denied in quiet hours, email is not", () => {
  const { p } = fresh();
  p.hour = 23;
  assert.equal(p.gate("acme-p2", "sms").allow, false);
  assert.equal(p.gate("acme-p2", "email").allow, true);
});

test("another tenant's person looks like an unknown id", () => {
  const { p } = fresh();
  assert.equal(p.send("globex", "acme-p1", "email", "x").status, 404);
});

test("rate limit is per tenant and refills with the clock", () => {
  const { p, tick } = fresh();
  const codes = Array.from({ length: 7 }, (_, i) => p.send("acme", "acme-p2", "email", `k${i}`).status);
  assert.deepEqual(codes, [202, 202, 202, 202, 202, 429, 429]);
  assert.equal(p.send("globex", "globex-p2", "email", "g").status, 202);
  tick(1000);
  assert.equal(p.send("acme", "acme-p2", "email", "later").status, 202);
});

test("same idempotency key queues once and delivers once", () => {
  const { p } = fresh();
  p.send("acme", "acme-p2", "email", "same");
  assert.deepEqual((p.send("acme", "acme-p2", "email", "same").body as { replay?: boolean }).replay, true);
  p.worker(); p.worker();
  assert.equal(p.outbox.length, 1);
  assert.equal(p.review().invariants.duplicateDeliveries, 0);
});

test("provider outage retries three times then dead-letters; recovery does not resend dead items", () => {
  const { p } = fresh();
  p.send("acme", "acme-p2", "email", "o1");
  p.providerDown = true;
  p.worker(); p.worker(); p.worker();
  assert.equal(p.outbox[0].status, "dead");
  p.providerDown = false;
  assert.equal(p.worker().sent, 0);
  assert.match(p.review().findings.join(" "), /dead-letter/);
});

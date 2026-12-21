import { test } from "node:test";
import assert from "node:assert/strict";
import { AuthService, FakeClock } from "../src/service.ts";

const req = (key: string, meals = 21, plan: "medicaid-mco" | "commercial" = "medicaid-mco") =>
  ({ idempotencyKey: key, memberName: "Dana Reyes", plan, condition: "type 2 diabetes", meals, actor: "dietitian:jlee" });

test("same idempotency key replays instead of creating a second authorization", () => {
  const s = new AuthService(new FakeClock());
  const a = s.request(req("k1"));
  const b = s.request(req("k1"));
  assert.ok(a.ok && b.ok);
  assert.equal(b.replayed, true);
  assert.equal(s.auths.size, 1);
  assert.equal(s.ledger.events.filter((e) => e.type === "requested").length, 1);
});

test("same key with a different body is rejected", () => {
  const s = new AuthService(new FakeClock());
  s.request(req("k1", 21));
  const r = s.request(req("k1", 30));
  assert.equal(r.ok, false);
});

test("member name never reaches the ledger", () => {
  const s = new AuthService(new FakeClock());
  s.request(req("k1"));
  assert.ok(!JSON.stringify(s.ledger.events).includes("Dana"));
});

test("approval is trimmed to the plan cap and an extreme request is denied", () => {
  const s = new AuthService(new FakeClock());
  const a = s.request(req("k1", 40, "commercial"));
  assert.ok(a.ok);
  assert.equal(a.auth.mealsApproved, 28);
  const d = s.request({ ...req("k2", 100, "commercial"), memberName: "Other" });
  assert.ok(d.ok);
  assert.equal(d.auth.status, "denied");
});

test("duplicate vendor delivery message is applied once", () => {
  const s = new AuthService(new FakeClock());
  s.request(req("k1", 21));
  s.processOne();
  s.vendorDelivery("AUTH-0001", 7, "ship-77");
  s.vendorDelivery("AUTH-0001", 7, "ship-77");
  s.processOne();
  s.processOne();
  assert.equal(s.auths.get("AUTH-0001")?.delivered, 7);
});

test("crash before ack redelivers after visibility timeout and still applies once", () => {
  const clock = new FakeClock();
  const s = new AuthService(clock);
  s.request(req("k1", 21));
  s.processOne({ crashAfterApply: true });
  assert.equal(s.processOne().processed, false);
  clock.advance(31_000);
  const again = s.processOne();
  assert.match(again.detail, /already applied/);
  assert.equal(s.ledger.events.filter((e) => e.type === "order_placed").length, 1);
});

test("a message that keeps failing lands in the dead-letter queue", () => {
  const clock = new FakeClock();
  const s = new AuthService(clock);
  s.queue.send({ dedupeId: "x", kind: "record_delivery", authId: "AUTH-9999", meals: 1 });
  for (let i = 0; i < 4; i++) {
    s.processOne({ crashAfterApply: true });
    clock.advance(31_000);
  }
  assert.equal(s.queue.depth().dlq, 1);
});

test("delivering everything closes the authorization and reconciliation says audit-ready", () => {
  const s = new AuthService(new FakeClock());
  s.request(req("k1", 14));
  s.processOne();
  s.vendorDelivery("AUTH-0001", 14, "ship-1");
  s.processOne();
  assert.equal(s.auths.get("AUTH-0001")?.status, "fulfilled");
  assert.equal(s.reconcile()[0]?.finding, "closed, audit-ready");
});

test("editing a past ledger event is detected by the chain check", () => {
  const s = new AuthService(new FakeClock());
  s.request(req("k1", 14));
  s.processOne();
  assert.equal(s.ledger.verify().ok, true);
  (s.ledger.events[1]!.data as Record<string, number>).meals = 999;
  const v = s.ledger.verify();
  assert.equal(v.ok, false);
  assert.equal(v.brokenAtSeq, 2);
});

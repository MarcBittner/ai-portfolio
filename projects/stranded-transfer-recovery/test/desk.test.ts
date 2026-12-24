import assert from "node:assert/strict";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { Desk, Refused, type NewTransfer } from "../src/desk.js";
import type { Behaviour, Transfer } from "../src/types.js";

const CENTS = 25_000_000;
let n = 0;
const input = (behaviour: Behaviour): NewTransfer => ({
  recipient: "Coffee exporter, Colombia", cents: CENTS, behaviour, idempotencyKey: `key-${++n}`,
});
const refused = (status: number) => (e: unknown) => e instanceof Refused && e.status === status;
const allMoneyIsSomewhere = (t: Transfer) =>
  assert.equal(Object.values(t.position).reduce((a, b) => a + b, 0), CENTS);

test("a normal transfer pays the bank once", async () => {
  const t = await new Desk(":memory:").create(input("pays"));
  assert.equal(t.status, "completed");
  assert.equal(t.position.recipient, CENTS);
  assert.equal(t.bankPayments, 1);
  allMoneyIsSomewhere(t);
});

test("after a timeout nothing may move the money anywhere else", async () => {
  for (const behaviour of ["timeout_paid", "timeout_rejected", "timeout_lost"] as const) {
    const desk = new Desk(":memory:");
    const t = await desk.create(input(behaviour));
    assert.equal(t.status, "unknown");
    assert.equal(t.position.partnerA, CENTS);
    await assert.rejects(desk.act(t.id, "reroute"), refused(409));
    await assert.rejects(desk.act(t.id, "refund"), refused(409));
    assert.equal(desk.partnerRequests(t.id, "B"), 0);
    allMoneyIsSomewhere(desk.get(t.id));
  }
});

test("asking the partner settles a payout the bank did receive", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("timeout_paid"));
  const t = await desk.act(id, "check");
  assert.equal(t.status, "completed");
  assert.equal(t.bankPayments, 1);
  await assert.rejects(desk.act(id, "reroute"), refused(409));
});

test("a final rejection allows the second partner, which pays once", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("timeout_rejected"));
  assert.equal((await desk.act(id, "check")).status, "rejected");
  const t = await desk.act(id, "reroute");
  assert.equal(t.status, "completed");
  assert.equal(t.partner, "B");
  assert.equal(t.position.partnerA, 0);
  assert.equal(t.bankPayments, 1);
  allMoneyIsSomewhere(t);
});

test("two clicks on the second partner pay once", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("rejects"));
  const results = await Promise.allSettled([desk.act(id, "reroute"), desk.act(id, "reroute")]);
  assert.deepEqual(results.map((r) => r.status), ["fulfilled", "rejected"]);
  assert.equal(desk.get(id).bankPayments, 1);
});

test("a refund walks the money back one leg at a time", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("rejects"));
  const t = await desk.act(id, "refund");
  assert.equal(t.status, "refunded");
  assert.equal(t.position.customer, CENTS);
  assert.equal(t.bankPayments, 0);
  assert.deepEqual(t.postings.slice(-3).map((p) => [p.from, p.to]),
    [["partnerA", "wallet"], ["wallet", "onramp"], ["onramp", "customer"]]);
});

test("a request the partner never got stays unknown until it is resent with the same key", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("timeout_lost"));
  const asked = await desk.act(id, "check");
  assert.equal(asked.status, "unknown");
  assert.equal(asked.history.at(-1)!.type, "no_record");
  await assert.rejects(desk.act(id, "refund"), refused(409));
  assert.equal(desk.partnerRequests(id, "A"), 0);
  const t = await desk.act(id, "resend");
  assert.equal(desk.partnerRequests(id, "A"), 1);
  assert.equal(t.status, "completed");
  assert.equal(t.bankPayments, 1);
});

test("a restarted worker replays its history and does not pay twice", async () => {
  const path = join(mkdtempSync(join(tmpdir(), "desk-")), "desk.db");
  const first = new Desk(path);
  const stopped = await first.create(input("crash"));
  assert.equal(stopped.status, "stopped");
  await assert.rejects(first.act(stopped.id, "reroute"), refused(409));
  first.close();

  const second = new Desk(path);
  const t = await second.act(stopped.id, "restart");
  assert.equal(t.status, "completed");
  assert.equal(t.bankPayments, 1);
  assert.equal(second.partnerRequests(t.id, "A"), 2);
  assert.equal(t.history.filter((e) => e.type === "scheduled" && e.step === "convert USD to USDC").length, 1);
  assert.equal(t.postings.length, 4);
  second.close();
});

test("the same idempotency key returns the same transfer, and not for another amount", async () => {
  const desk = new Desk(":memory:");
  const body = input("pays");
  const [one, two] = await Promise.all([desk.create(body), desk.create(body)]);
  assert.equal(one.id, two.id);
  assert.equal(desk.list().filter((t) => t.id === one.id).length, 1);
  await assert.rejects(desk.create({ ...body, cents: 100 }), refused(422));
});

test("postings cannot be edited or removed", async () => {
  const desk = new Desk(":memory:");
  await desk.create(input("pays"));
  assert.throws(() => desk.db.exec("UPDATE postings SET cents = 1"), /append-only/);
  assert.throws(() => desk.db.exec("DELETE FROM postings"), /append-only/);
});

test("reset leaves one transfer waiting for a decision", async () => {
  const desk = new Desk(":memory:");
  await desk.reset();
  const stuck = desk.list().filter((t) => t.status === "unknown");
  assert.equal(stuck.length, 1);
  assert.equal(stuck[0]!.cents, CENTS);
});

test("a transfer cannot collect history without end", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("timeout_lost"));
  await assert.rejects(async () => { for (let i = 0; i < 300; i++) await desk.act(id, "check"); }, /Reset sample data/);
  assert.ok(desk.get(id).history.length < 210);
});

test("a crash while the answer is being saved leaves a transfer that a restart can finish", async () => {
  const desk = new Desk(":memory:");
  const { id } = await desk.create(input("crash"));
  desk.db.exec("CREATE TRIGGER fail BEFORE UPDATE ON transfers BEGIN SELECT RAISE(ABORT, 'disk gone'); END");
  await assert.rejects(desk.act(id, "restart"), /disk gone/);
  assert.equal(desk.get(id).position.partnerA, CENTS);
  desk.db.exec("DROP TRIGGER fail");
  const t = await desk.act(id, "restart");
  assert.equal(t.status, "completed");
  assert.equal(t.bankPayments, 1);
  allMoneyIsSomewhere(t);
});

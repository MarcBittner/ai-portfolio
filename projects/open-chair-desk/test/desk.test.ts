import { test } from "node:test";
import assert from "node:assert/strict";
import { initial, rank, readReply, replay, stats, step, TOUR, type Action, type State } from "../web/desk.ts";

const run = (...a: Action[]): State => a.reduce(step, initial());
const offer = (patientId = "p1", slotId = "s1"): Action => ({ type: "draft", slotId, patientId });
const send: Action = { type: "send", offerId: "o1", message: "Time at 11:00 AM?" };

test("a plain yes to a sent text books the opening", () => {
  const s = run(offer(), send, { type: "reply", offerId: "o1", text: "Yes!" });
  assert.equal(s.slots[0]!.bookedBy, "p1");
  assert.deepEqual(stats(s), { filled: 1, open: 2, minutes: 60, value: 260, texts: 1 });
});

test("a late yes never books a filled opening twice", () => {
  const s = run(offer(), send, { type: "expire", offerId: "o1" }, offer("p2"), { ...send, offerId: "o2" }, { type: "reply", offerId: "o2", text: "yes" }, { type: "reply", offerId: "o1", text: "yes" });
  assert.equal(s.slots[0]!.bookedBy, "p2");
  assert.equal(stats(s).filled, 1);
  assert.match(s.log.at(-1)!.what, /already filled, so nothing was booked/);
});

test("anything but a plain yes or no goes to a person", () => {
  for (const t of ["yes but can I come at 11:30?", "maybe", "no problem, yes", "yes?", "who is this"]) assert.equal(readReply(t), "unclear", t);
  const s = run(offer(), send, { type: "reply", offerId: "o1", text: "yes if my ride comes" });
  assert.equal(s.slots[0]!.bookedBy, undefined);
  assert.equal(s.offers[0]!.status, "with a person");
});

test("consent, text gap, chair and length keep people off the list", () => {
  const why = Object.fromEntries(rank(initial(), "s1").map((r) => [r.patient.id, r.blocked.join()]));
  assert.match(why.p4!, /not agreed/);
  assert.match(why.p5!, /days between texts/);
  assert.match(why.p6!, /dentist chair/);
  assert.match(run(offer("p4")).error, /Not allowed/);
});

test("STOP ends texting", () => {
  const s = run(offer(), send, { type: "reply", offerId: "o1", text: "STOP" });
  assert.equal(s.patients[0]!.smsOk, false);
});

test("nothing is sent without approval, and held offers need a manager", () => {
  const s = run(offer("p6", "s2"), { type: "send", offerId: "o1", message: "1:30 PM" });
  assert.equal(s.offers[0]!.status, "needs manager");
  assert.match(s.error, /approved draft/);
  assert.equal(step(step(s, { type: "approve", offerId: "o1" }), { type: "send", offerId: "o1", message: "1:30 PM" }).offers[0]!.status, "sent");
});

test("a discarded or rule-closed draft does not block the patient", () => {
  for (const a of [{ type: "discard", offerId: "o1" }, { type: "rules", rules: initial().rules }] as Action[]) {
    const s = run(offer(), a, offer());
    assert.equal(s.error, "");
    assert.equal(s.offers[1]!.status, "draft");
  }
});

test("wrong input names the field", () => {
  assert.match(run(offer(), { ...send, message: "hello" }).error, /^Message:/);
  assert.match(run({ type: "rules", rules: { minGapDays: NaN, managerAbove: 1, managerForInsurance: true } }).error, /^Days between texts:/);
  assert.match(run({ type: "add", name: " ", visit: "Cleaning", smsOk: true }).error, /^Name:/);
});

test("the tour runs from start to end without an error", () => {
  TOUR.forEach((_, i) => assert.equal(replay(i).error, "", `step ${i + 1}`));
  assert.equal(replay(TOUR.length - 1).slots[0]!.bookedBy, "p2");
});

import assert from "node:assert/strict";
import { test } from "node:test";
import { Desk, judge, scoreOf } from "../src/desk";

const by = (desk: Desk, title: RegExp) => desk.problems().find((p) => title.test(p.title))!;

test("what customers say is checked against what they do", () => {
  const desk = new Desk();
  assert.equal(by(desk, /filters/).verdict, "Loud, not lived");
  assert.equal(by(desk, /free samples/).verdict, "Possible 10x");
  assert.equal(judge({ asked: 2, doing: 4, askedAndDoing: 2, rivals: "most", hours: 8 }).verdict, "Table stakes");
  assert.equal(desk.problems()[0].title, "Stop two campaigns messaging the same creator");
  assert.equal(desk.problems().at(-1)!.verdict, "Loud, not lived");
  assert.equal(scoreOf(39, 10800, 6), 8.3);
});

test("the agency view counts agencies only", () => {
  const desk = new Desk();
  const all = desk.problems().find((p) => p.id === 1)!;
  const agencies = desk.problems("agency").find((p) => p.id === 1)!;
  assert.deepEqual([all.asked, agencies.asked], [9, 1]);
});

test("saying no needs a reason and produces a note to the accounts that asked", () => {
  const desk = new Desk();
  assert.throws(() => desk.decide(1, "not now", "no"), /reason/);
  desk.decide(1, "not now", "Only two accounts lose time to it today");
  assert.match(desk.detail(1).note, /^To: .*Trailhead Apparel.*\n\nWe are not building this now/);
  assert.equal(desk.plan().refused.length, 1);
});

test("an unbacked request cannot ship without a written override", () => {
  assert.throws(() => new Desk().decide(1, "ship", ""), /Usage does not back/);
});

test("the cycle cannot exceed its engineer-weeks, and reopening frees them", () => {
  const desk = new Desk();
  desk.decide(5, "ship", "");
  desk.decide(7, "ship", "");
  assert.equal(desk.plan().used, 12);
  assert.throws(() => desk.decide(3, "ship", ""), /Over capacity/);
  desk.decide(5, "open", "");
  desk.decide(3, "ship", "");
  assert.equal(desk.plan().used, 6);
});

test("a logged call adds the account to the ask once", () => {
  const desk = new Desk();
  const before = desk.problems().find((p) => p.id === 2)!;
  desk.logCall(10, 2, "churn", "We could not tell which samples paid off.");
  desk.logCall(10, 2, "churn", "Said it again.");
  const after = desk.problems().find((p) => p.id === 2)!;
  assert.equal(after.asked, before.asked + 1);
  assert.equal(after.atRisk, before.atRisk + 7200);
  assert.equal(desk.detail(2).calls[0].quote, "Said it again.");
  assert.throws(() => desk.logCall(999, 2, "churn", "Unknown account here"), /account/);
});

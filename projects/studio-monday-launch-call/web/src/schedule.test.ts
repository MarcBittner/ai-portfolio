import { expect, test } from "vitest";
import { addWorkdays, weeksLate } from "./dates.ts";
import { simulate } from "./schedule.ts";
import type { Load } from "./schedule.ts";

const load = (over: Partial<Load> = {}): Load => ({
  rounds: 1, roundWeeks: 1, need: [0, 10, 0, 0, 0], prepWeeks: 0, prepNeed: [0, 0, 0, 0, 0], approvalDays: 0,
  checkDays: 0, ...over,
});
const crew = (...days: number[]) => () => days;

test("two rounds, a week of preparation and three days of approval launch on Thursday 4 February", () => {
  // 15 working days from Monday 11 January end on 29 January; three days of approval end on 3 February
  const { runs } = simulate([load({ rounds: 2, prepWeeks: 1, approvalDays: 3 })], crew(9, 10, 9, 9, 9));
  expect(runs[0].launch).toBe(18);
  expect(addWorkdays("2027-01-11", 18)).toBe("2027-02-04");
});

test("half the people take twice the time, and the wait is put down to that craft", () => {
  const { runs } = simulate([load()], crew(9, 5, 9, 9, 9));
  expect(runs[0].launch).toBe(10);
  expect(runs[0].waited[1]).toBeCloseTo(1);
});

test("the first in line takes the shared people, the second waits for them", () => {
  const { runs } = simulate([load({ rounds: 2 }), load()], crew(9, 10, 9, 9, 9));
  expect(runs.map((r) => r.launch)).toEqual([10, 15]);
});

test("someone behind in the queue uses what is left over", () => {
  // the second needs 5 of the 5 days left each week
  const { runs } = simulate([load({ rounds: 2, need: [0, 5, 0, 0, 0] }), load({ need: [0, 5, 0, 0, 0] })], crew(0, 10, 0, 0, 0));
  expect(runs.map((r) => r.launch)).toEqual([10, 5]);
});

test("freelancers count only from the week they start until their booking ends", () => {
  const { runs } = simulate([load({ rounds: 2 })], (w) => [0, w === 1 ? 10 : 5, 0, 0, 0]);
  // week 1: half a round; week 2: a full one; week 3: the last half
  expect(runs[0].launch).toBe(15);
});

test("a craft nobody has means no launch date", () => {
  expect(simulate([load()], crew(9, 0, 9, 9, 9)).runs[0].launch).toBeNull();
});

test("a part that is stuck means no launch date, and its team keeps taking people", () => {
  const { runs } = simulate([load({ rounds: Infinity, need: [0, 5, 0, 0, 0] }), load()], crew(9, 10, 9, 9, 9));
  expect(runs[0].launch).toBeNull();
  // 5 of the 10 days are gone every week
  expect(runs[1].launch).toBe(10);
});

test("checking outputs by hand takes reviewers away from the next launch", () => {
  const first = load({ rounds: 0, checkDays: 3 });
  const second = load({ need: [0, 0, 0, 0, 4] });
  expect(simulate([first, second], crew(9, 9, 9, 9, 7)).runs[1].launch).toBe(5);
  // 4 days needed, 1 left each week
  expect(simulate([first, second], crew(9, 9, 9, 9, 4)).runs[1].launch).toBe(20);
});

test("more checking than reviewers is reported, not rounded away", () => {
  expect(simulate([load({ rounds: 0, checkDays: 5 })], crew(9, 9, 9, 9, 4)).shortOfReviewers).toBe(true);
  expect(simulate([load({ rounds: 0, checkDays: 4 })], crew(9, 9, 9, 9, 4)).shortOfReviewers).toBe(false);
});

test("a launch one day late costs a started week", () => {
  expect(weeksLate("2027-02-08", "2027-02-08")).toBe(0);
  expect(weeksLate("2027-02-08", "2027-02-09")).toBe(1);
  expect(weeksLate("2027-02-08", "2027-02-16")).toBe(2);
});

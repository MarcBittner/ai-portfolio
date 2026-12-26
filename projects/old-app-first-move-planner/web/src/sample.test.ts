import { expect, test } from "vitest";
import { keyOf, knots, safeFollowers } from "./knots";
import { readLog } from "./log";
import { TEAM, order, type Team } from "./plan";
import { GUARDED, PROPOSAL, TICKETS, sampleLog } from "./sample";
import { verdict } from "./work";

const { endpoints } = readLog(sampleLog());
const safe = new Set(safeFollowers(endpoints).map((f) => keyOf(f.endpoint, f.table)));
const decided = new Set([...safe, "POST /letters > visits"]);
const inTime = (follows: Set<string>, team: Team = TEAM) => {
  const plan = order(endpoints, follows, knots(endpoints, follows), new Map(Object.entries(TICKETS)), new Set(GUARDED), team);
  return { plan, tickets: plan.steps.filter((s) => s.done <= team.contractEnd).reduce((n, s) => n + s.tickets, 0) };
};

test("the sample as it opens: calls less failures, by hand", () => {
  // messages 45-1, letters 38-2, documents 33-4, patients 22-1, revoke 4, articles 3 = 137; the webhook 71-9 = 62
  expect(verdict(endpoints, new Set(), new Set(PROPOSAL))).toMatchObject({ torn: 137, tornBy: 6, secondWrites: 62 });
  expect(knots(endpoints, new Set()).map((k) => k.tables.length)).toEqual([10]);
  expect(inTime(new Set()).tickets).toBe(0);
});

test("after the harmless writes, then after the one decision", () => {
  expect(knots(endpoints, safe)).toHaveLength(6);
  expect(verdict(endpoints, safe, new Set(PROPOSAL)).torn).toBe(36);
  expect(knots(endpoints, decided)).toHaveLength(7);
  expect(verdict(endpoints, decided, new Set([...PROPOSAL, "POST /payments/webhook"])).clean).toBe(true);
  // booking 9+6+4+7, letters 8+3, documents 6, sessions 2
  expect(inTime(decided).tickets).toBe(45);
});

test("a contract that ends in week 8 puts the letters first", () => {
  const { plan } = inTime(decided, { ...TEAM, contractEnd: 8 });
  expect(plan.steps[0].knot.id).toBe("letters");
  expect(plan.steps.slice(1).every((s) => s.alone)).toBe(true);
});

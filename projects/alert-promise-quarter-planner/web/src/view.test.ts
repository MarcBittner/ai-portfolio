import { expect, test } from "vitest";
import { best, judge, options } from "./plan";
import { FRESH, boardNote, clock, headline, leftOut, over, quarter, sayCause } from "./view";

test("a larger customer grows the storm by the same people, and the best plan still holds", () => {
  const q = quarter({ ...FRESH, bigger: 90_000 });
  expect(q.days.map((d) => d.people)).toEqual([90_000, 90_000, 152_000, 90_000, 90_000]);
  expect(judge(q, FRESH.chosen).broken).toBe(5);
  expect(judge(q, best(q)).broken).toBe(0);
});

test("a tighter promise can be out of reach, and that is said", () => {
  const q = quarter({ ...FRESH, minutes: 2 });
  const plan = best(q), j = judge(q, plan);
  expect(j.broken).toBeGreaterThan(0);
  expect(boardNote(q, plan, j, plan, j, options(q)[0])).toContain(`it breaks on ${j.broken} of 5 modeled days`);
});

test("too much work is named by skill", () => {
  const q = quarter(FRESH);
  expect(over(q, FRESH.chosen)).toEqual([]);
  // backend: 10 + 6 + 9 + 5 + 6 + 3 + 5 + 5 + 1 + 6 + 0 + 1 = 57 of 36
  expect(over(q, q.items.map((i) => i.id))[0]).toBe("backend is 21 weeks over");
});

test("the note says what is not done and what it is worth", () => {
  const q = quarter(FRESH), plan = best(q), j = judge(q, plan);
  const text = boardNote(q, plan, j, plan, j, options(q)[0]);
  expect(text).toContain("Draw an alert area on a map ($310k)");
  expect(text).toContain("a backend contractor for $55k. That adds Draw an alert area on a map and drops New look for the dashboard. After bought services it brings $250k more, before the contractor is paid.");
});

test("times read like a clock", () => {
  expect([clock(1715), clock(45), clock(null)]).toEqual(["28 min 35 s", "45 s", "not within an hour"]);
});

test("a plan that is too much work is not praised, and dropped contracts are named", () => {
  const q = quarter({ ...FRESH, gone: ["4"] }), before = best(quarter(FRESH));
  expect(over(q, before)).toEqual(["cloud is 3 weeks over"]);
  expect(headline(q, judge(q, before), over(q, before))).toContain("too much work");
  expect(leftOut(q, best(q))).toContain("Single sign-on");
  expect(leftOut(q, before)).toBe("");
  const plan = best(q), j = judge(q, plan);
  expect(boardNote(q, plan, j, plan, j, options(q)[0])).toMatch(/a cloud hire for \$45k\. That keeps a signed contract\. It adds Single sign-on.*it brings \$70k less, before the hire is paid\./);
});

test("a cause that does not save the day by itself says so", () => {
  expect(sayCause({ step: "outage", after: 215 }, 120)).toBe("No texts leave while the provider is down. Without that: 3 min 35 s, still too slow.");
  expect(sayCause({ step: "outage", after: 215 }, 300)).toBe("No texts leave while the provider is down. Without that: 3 min 35 s.");
});

test("the note says that the times are calculated", () => {
  const q = quarter(FRESH), plan = best(q), j = judge(q, plan), draft = judge(q, FRESH.chosen);
  expect(boardNote(q, plan, j, plan, j, undefined)).toContain("calculated from the speed of each step");
  expect(boardNote(q, FRESH.chosen, draft, plan, j, undefined)).toContain("The best plan we found keeps the promise on all modeled days and brings $660k.");
});

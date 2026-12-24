import { expect, test } from "vitest";
import type { Plan } from "./types";
import { changed, FRESH, lanes, toCsv, usd } from "./view";

const plan: Plan = { dual: 2, copy: 3, source: "claims", rate: 120, dies: false, first: 17, share: 10, all: 19, stop: 24, back: null, key: "version" };
const spans = (p: Plan, ready: number | null) => lanes({ plan: p, ready }).map((l) => l.bars.map((b) => [b.from, b.to]));

test("the lanes cover the days the plan says", () => {
  expect(spans(plan, 5)).toEqual([[[1, 23]], [[2, 28]], [[3, 5]], [[5, 16]], [[1, 16], [17, 18], [19, 28]]]);
});

test("same-day moves, no stop and going back", () => {
  expect(spans({ ...plan, first: 19, stop: null, back: 25 }, 5)).toEqual([[[1, 28]], [[2, 28]], [[3, 5]], [[5, 18]], [[1, 18], [19, 24], [25, 28]]]);
});

test("a copy that never ends has nothing to compare", () => {
  expect(spans(plan, null).slice(2, 4)).toEqual([[[3, 28]], []]);
});

test("a change can be undone", () => {
  const s = changed(FRESH, plan, { dual: 1 });
  expect([s.plan!.dual, s.undo]).toEqual([1, [plan]]);
});

test("money and the list for member services", () => {
  expect(usd(-123456)).toBe("-$1,234.56");
  expect(toCsv([{ member: "F1-1", old: [100, 250], new: [0, 5], right: [0, 5] }]).split("\n")[1]).toBe("F1-1,1.00,0.00,2.50,0.05");
});

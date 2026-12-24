import { expect, test } from "vitest";
import type { Plan, Result } from "./types";
import { adviceChange, freeFrom, move, percent, prototypeCost, slack, tightest, withoutUnknown } from "./view";

const result = (order: string[], extra: Partial<Result> = {}): Result => ({
  order, best: true, outcomes: 1, complete: true, kept: 1, reports: [], change: null, this_week: [], engineers: [], busy: [],
  builds: order.map((id) => ({ id, name: id.toUpperCase(), crew: [], built: 1, live: 2, effect: "", why: "" })),
  hold: [], steps: [], label_hours: [], trust: [], slip: 0, ...extra,
});

test("a build moves one place and stops at the ends", () => {
  expect(move(["a", "b", "c"], "b", -1)).toEqual(["b", "a", "c"]);
  expect(move(["a", "b", "c"], "c", 1)).toEqual(["a", "b", "c"]);
});

test("a changed first build is explained by why the old one is now on hold", () => {
  const now = result(["db"], { hold: [{ id: "grader", name: "GRADER", asked_by: "", effort: 1, effect: "", put_first: [], reason: "Misses too much." }] });
  expect(adviceChange(result(["grader", "db"]), now)).toBe("The advice changed. First was GRADER, now it is DB. GRADER: Misses too much.");
});

test("no message when the order is the same, one when only the rest moved", () => {
  expect(adviceChange(result(["a", "b"]), result(["a", "b"]))).toBe("");
  expect(adviceChange(result(["a", "b"]), result(["a"]))).toBe("The advice changed. A stays first, the rest of the order is new.");
  expect(adviceChange(result(["a"]), result([]))).toContain("no build");
});

test("engineers are free from the first week after which some are always idle", () => {
  expect(freeFrom([3, 3, 3, 3], [3, 2, 3, 0])).toBe(4);
  expect(freeFrom([3, 3], [3, 3])).toBeNull();
});

test("the tightest step is the one with most scenarios waiting over all weeks", () => {
  const step = (id: "run" | "grade", waiting: number[]) => ({ id, name: id, who: id, waiting, hours: [], used: [] });
  expect(tightest(result([], { steps: [step("run", [5, 5]), step("grade", [0, 40])] }))?.id).toBe("grade");
});

test("the hours lost to prototypes are added up per group", () => {
  const pool = (who: string) => ({ who, hours: 10 });
  const plan = { pools: { attack: pool("Red-teamers"), run: pool("Slots"), grade: pool("Reviewers"), write: pool("Researchers") },
    builds: [{ drain: { attack: 10 } }, { drain: { attack: 12, grade: 4 } }, { drain: {} }] } as unknown as Plan;
  expect(prototypeCost(plan)).toBe("red-teamers 22 h, reviewers 4 h");
});

test("the slack speaks only of the reports that are on time", () => {
  expect(slack(result(["a"], { kept: 1, slip: 100 }))).toBe("The report on time stays on time even if every build takes twice as long.");
  expect(slack(result(["a"], { kept: 4, slip: 30 }))).toBe("The 4 reports on time stay on time even if every build takes 30% longer.");
  expect(slack(result(["a"], { slip: 0 }))).toContain("No slack");
  expect(slack(result([], { slip: null }))).toBe("");
});

test("percent keeps one decimal and builds gone from a new plan leave the order", () => {
  expect(percent(0.0579)).toBe("5.8%");
  expect(withoutUnknown(["a", "x"], [{ id: "a" }])).toEqual(["a"]);
});

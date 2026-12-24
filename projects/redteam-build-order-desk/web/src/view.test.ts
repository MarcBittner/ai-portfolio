import { expect, test } from "vitest";
import type { Result } from "./types";
import { adviceChange, freeFrom, move, percent, tightest, withoutUnknown } from "./view";

const result = (order: string[], extra: Partial<Result> = {}): Result => ({
  order, best: true, outcomes: 1, complete: true, kept: 1, reports: [], change: null, this_week: [], engineers: [], busy: [],
  builds: order.map((id) => ({ id, name: id.toUpperCase(), crew: [], built: 1, live: 2, why: "" })),
  hold: [], steps: [], label_hours: [], trust: [], slip: 0, ...extra,
});

test("a build moves one place and stops at the ends", () => {
  expect(move(["a", "b", "c"], "b", -1)).toEqual(["b", "a", "c"]);
  expect(move(["a", "b", "c"], "c", 1)).toEqual(["a", "b", "c"]);
});

test("a changed first build is explained by why the old one is now on hold", () => {
  const now = result(["db"], { hold: [{ id: "grader", name: "GRADER", asked_by: "", effort: 1, put_first: [], reason: "Misses too much." }] });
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

test("percent keeps one decimal and builds gone from a new plan leave the order", () => {
  expect(percent(0.0579)).toBe("5.8%");
  expect(withoutUnknown(["a", "x"], [{ id: "a" }])).toEqual(["a"]);
});

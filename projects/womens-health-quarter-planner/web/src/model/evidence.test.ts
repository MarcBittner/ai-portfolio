import { expect, test } from "vitest";
import { countedLift, liftInterval, readBeta } from "./evidence";
import { launch } from "./fixtures";

// Newcombe (1998), worked example: 56/70 against 48/80 gives 0.0524 to 0.3339.
test("interval matches the published worked example", () => {
  const r = liftInterval({ members: 70, helped: 56, controlMembers: 80, controlHelped: 48 });
  expect(r.lift).toBeCloseTo(20, 6);
  expect(r.low).toBeCloseTo(5.24, 1);
  expect(r.high).toBeCloseTo(33.39, 1);
});

test("a big beta with no difference is flat and counts for nothing", () => {
  const l = launch({ plannedLift: 5, worthLift: 2, beta: { members: 10000, helped: 4010, controlMembers: 10000, controlHelped: 4000 } });
  expect(readBeta(l).verdict).toBe("flat");
  expect(countedLift(l)).toBe(0);
});

test("a clear beta counts at what it measured, not at what was planned", () => {
  const l = launch({ plannedLift: 9, worthLift: 2, beta: { members: 10000, helped: 4500, controlMembers: 10000, controlHelped: 4000 } });
  expect(readBeta(l).verdict).toBe("working");
  expect(countedLift(l)).toBeCloseTo(5, 6);
});

test("a small beta is unclear and counts at half of what it measured", () => {
  const l = launch({ plannedLift: 9, worthLift: 2, beta: { members: 100, helped: 44, controlMembers: 100, controlHelped: 40 } });
  expect(readBeta(l).verdict).toBe("unclear");
  expect(countedLift(l)).toBeCloseTo(2, 6);
});

test("no beta counts at half of the plan", () => {
  expect(countedLift(launch({ plannedLift: 6 }))).toBe(3);
});

test("a beta that hurts members never counts above zero", () => {
  const l = launch({ worthLift: 2, beta: { members: 100, helped: 30, controlMembers: 100, controlHelped: 40 } });
  expect(countedLift(l)).toBe(0);
});

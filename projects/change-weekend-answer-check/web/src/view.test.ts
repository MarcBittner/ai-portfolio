import { expect, test } from "vitest";
import type { Scenario } from "./types";
import { clock, moved, place, range, score, steps, ticks, withFact } from "./view";

const step = (start: number | null, minutes: number, backout: number) => ({ start, minutes, backout }) as any;

test("the timeline is long enough to show a backout that runs past the window", () => {
  const g = { steps: [step(1650, 120, 90), step(null, 60, 60)], times: { windows: [[1200, 1800]] } } as any;
  expect(range(g)).toEqual([1140, 1920]);
});

test("clock crosses midnight and the end of the week", () => {
  expect(clock("Sat", 1200)).toBe("Sat 20:00");
  expect(clock("Sat", 1530)).toBe("Sun 01:30");
  expect(clock("Sat", 2880)).toBe("Mon 00:00");
  expect(clock("Sat", -60)).toBe("Fri 23:00");
});

test("bars are clipped to the axis and ticks stay readable", () => {
  expect(place([0, 100], 50, 200)).toEqual({ left: "50%", width: "50%" });
  expect(ticks([1140, 1920]).length).toBeLessThanOrEqual(12);
  expect(ticks([0, 7 * 1440]).length).toBeLessThanOrEqual(12);
});

test("changing a fact leaves the first brief alone", () => {
  const sc = { changes: [{ due: "Sun 02:00" }] } as unknown as Scenario;
  expect(withFact(sc, ["changes", 0, "due"], "Sat 23:00").changes[0].due).toBe("Sat 23:00");
  expect(sc.changes[0].due).toBe("Sun 02:00");
});

test("only answers that were graded before and changed are named", () => {
  expect(moved({ 1: "Accept", 2: "Reject" }, { 1: "Reject", 2: "Reject", 3: "Accept" }, { 1: "Answer B", 2: "A", 3: "C" }))
    .toEqual(["Answer B went from Accept to Reject"]);
});

test("a point cleared by setting findings aside does not read as clean", () => {
  const s = (open: number, aside: number) => score(open, aside, "rule broken", "rules broken", "No rule broken");
  expect([s(3, 0), s(1, 2), s(0, 2), s(0, 0)]).toEqual(["3 rules broken", "1 rule broken", "2 set aside by you", "No rule broken"]);
  expect([steps(0), steps(1), steps(4)]).toEqual(["0 steps", "1 step", "4 steps"]);
});

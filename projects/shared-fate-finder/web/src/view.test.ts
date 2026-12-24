import { expect, test } from "vitest";
import type { Box, Cost, State } from "./types";
import { clock, costLine, crosses, dedent, disagreement, nextStep, percent, statusLine, tone } from "./view";

const box = (share: number, p99 = 10) => ({ sent: 100, good: share * 100, failed: 0, waiting: 0, share, p50: 5, p99 }) as Box;
const cost = (p99: number) => ({ area: "payouts", at: "", processes: 1, boxes: { payouts: box(1, p99) } }) as Cost;

test("a loss is never rounded away", () => {
  expect(percent(0.996)).toBe("99%");
  expect(percent(1)).toBe("100%");
  expect(percent(0.004)).toBe("<1%");
  expect(percent(0.29)).toBe("29%");
  expect(percent(null)).toBe("–");
});

test("a box without a measurement has no colour, whatever the code predicts", () => {
  expect(tone(null)).toBe("none");
  expect(tone(undefined)).toBe("none");
  expect([tone(0.95), tone(0.94), tone(0.49)]).toEqual(["good", "warn", "bad"]);
});

test("a box predicted safe and measured broken is marked", () => {
  const safe = { lost: 0, stays: 0, via: [] };
  expect(disagreement(box(0.1), safe, false)).toContain("worse");
  expect(disagreement(box(0.9), safe, false)).toBeNull();
  expect(disagreement(box(1), { lost: 1, stays: 0, via: [] }, false)).toContain("better");
  expect(disagreement(box(1), { lost: 1, stays: 0, via: [] }, true)).toBeNull();
});

test("only areas in different slices are apart", () => {
  const slices = [["claims"], ["signin", "appointments"]];
  expect(crosses(slices, "claims", "signin")).toBe(true);
  expect(crosses(slices, "signin", "appointments")).toBe(false);
  expect(crosses([["claims", "signin"]], "claims", "signin")).toBe(false);
});

test("the cost is told also when it speaks against the cut", () => {
  expect(costLine(cost(50), cost(130), "Payouts")).toContain("slower with the cut: 50 ms before and 130 ms after");
  expect(costLine(cost(50), cost(52), "Payouts")).toContain("about as long");
});

test("everybody sees who runs what and for how long", () => {
  const task = { what: "Break claims", by: "Visitor 7", step: "", running: 3, left: 17 };
  expect(statusLine({ status: "ready", task } as State, "Visitor 9")).toBe("Visitor 7 runs “Break claims”, about 17 s to go.");
  expect(statusLine({ status: "ready", task } as State, "Visitor 7")).toBe("You run “Break claims”, about 17 s to go.");
});

test("a measurement from another day shows its day", () => {
  const now = new Date(2030, 0, 2, 9, 0, 0);
  expect(clock(new Date(2030, 0, 2, 8, 0, 0).toISOString(), now)).not.toContain("2030");
  expect(clock(new Date(2030, 0, 1, 8, 0, 0).toISOString(), now)).toContain("2030");
});

test("the page says what to press next", () => {
  const state = (layout: string, one: object, slices: object) => ({ status: "ready", task: null, layout, grids: { one, slices } }) as unknown as State;
  expect(nextStep(state("one", {}, {}))?.text).toContain("Press Break claims");
  expect(nextStep(state("one", { claims: {} }, {}))?.tab).toBe("plan");
  expect(nextStep(state("slices", {}, {}))?.text).toContain("Reset sample data");
  expect(nextStep(state("slices", {}, { claims: {} }))?.tab).toBe("stays");
});

test("the shared indent of a piece of code is taken away", () => {
  expect(dedent(["    a", "", "      b"])).toEqual(["a", "", "  b"]);
});

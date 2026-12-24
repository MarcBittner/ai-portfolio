import { expect, test } from "vitest";
import type { Box, Cost, State } from "./types";
import { costLine, crosses, disagreement, percent, statusLine, tone } from "./view";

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
  expect(statusLine({ status: "ready", task } as State)).toBe("Visitor 7 runs “Break claims”, about 17 s to go.");
});

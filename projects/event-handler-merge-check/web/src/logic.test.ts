import { expect, test } from "vitest";
import { gutter, moved, ranges, verdict } from "./logic";
import type { Report } from "./types";

const report = (...wrong: [number, number][]): Report => ({
  merge: wrong.every(([w]) => w === 0), tried: wrong.reduce((s, [, t]) => s + t, 0), wrong: wrong.reduce((s, [w]) => s + w, 0),
  rows: wrong.map(([w, t], i) => ({ id: `r${i}`, name: `Trouble ${i}`, tried: t, wrong: w, example: null, trial: null })), notes: [], notRun: [],
});

test("the verdict counts trials", () => {
  expect(verdict(report([0, 1], [3, 9]))).toBe("Do not merge: 3 of 10 trials end wrong");
  expect(verdict(report([0, 1234]))).toBe("No wrong end in 1,234 trials");
});

test("a repair shows what it settles and what is still wrong", () => {
  expect(moved(report([0, 1], [3, 9], [2, 2], [4, 9]), report([0, 1], [0, 11], [0, 0], [5, 12]))).toEqual([
    { name: "Trouble 1", before: "3 of 9", after: "0 of 11", settled: true },
    { name: "Trouble 2", before: "2 of 2", after: "none left to try", settled: true },
    { name: "Trouble 3", before: "4 of 9", after: "5 of 12", settled: false },
  ]);
});

test("line numbers are put together", () => {
  expect(ranges([3, 4, 5, 9])).toBe("3 to 5, 9");
  expect(gutter("a\nb\n")).toBe("1\n2\n3");
});

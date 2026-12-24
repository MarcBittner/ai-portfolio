import { describe, expect, it } from "vitest";
import { agentsNeeded, average, percentile } from "./percentile";

const waits = [12, 3, 40, 7, 25, 18, 9, 31, 5, 22];

describe("waiting times", () => {
  it("finds a percentile", () => {
    const sorted = [...waits].sort((left, right) => left - right);
    expect(percentile(waits, 90)).toBe(sorted[Math.ceil(0.9 * waits.length) - 1]);
    expect(percentile(waits, 10)).toBe(3);
    expect(percentile([7], 50)).toBe(7);
    expect(percentile([], 90)).toBe(0);
  });

  it("averages", () => {
    expect(average(waits)).toBe(waits.reduce((sum, wait) => sum + wait, 0) / waits.length);
    expect(average([])).toBe(0);
  });

  it("plans staff", () => {
    expect(agentsNeeded(100, 240_000, 0.8)).toBe(Math.ceil((100 * 240_000) / 3_600_000 / 0.8));
  });
});

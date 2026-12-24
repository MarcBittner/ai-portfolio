import { describe, expect, it } from "vitest";
import { interval, pairsNeeded, tQuantile } from "./stats";

describe("the range around a paired difference", () => {
  it("matches the printed t table", () => {
    expect(tQuantile(0.95, 5)).toBeCloseTo(2.015, 3);
    expect(tQuantile(0.95, 9)).toBeCloseTo(1.833, 3);
    expect(tQuantile(0.975, 30)).toBeCloseTo(2.042, 3);
    expect(tQuantile(0.99, 1)).toBeCloseTo(31.821, 2);
  });

  // Differences 1..6: mean 3.5, variance 17.5/5 = 3.5, sd 1.8708, standard error 0.76376, times 2.015 = 1.539.
  it("matches a range worked out by hand", () => {
    const r = interval([1, 2, 3, 4, 5, 6], 0.9);
    expect(r.mean).toBe(3.5);
    expect(r.lo).toBeCloseTo(1.961, 3);
    expect(r.hi).toBeCloseTo(5.039, 3);
  });

  it("widens when the bar is raised", () => {
    const at = (level: number) => interval([1, 2, 3, 4, 5, 6], level).lo;
    expect(at(0.98)).toBeLessThan(at(0.9));
  });

  // (1.645 + 0.842)^2 * (100 / 50)^2 = 6.183 * 4 = 24.7, rounded up.
  it("says how many pairs would see a win of a given size", () => {
    expect(pairsNeeded(100, 50, 0.9)).toBe(25);
  });
});

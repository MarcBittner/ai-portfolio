import { describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS, annualised, expansionSize, frequencyOf, requiredSize } from "./sampling";

describe("sample size", () => {
  it("reads the frequency from how often the control really ran, scaled to a year", () => {
    // 1 Jan to 30 Sep is 273 days. 3 * 365 / 273 = 4.01, 74 * 365 / 273 = 98.9
    expect(annualised(3, 273)).toBe(4);
    expect(frequencyOf(annualised(3, 273))).toBe("quarterly");
    expect(annualised(74, 273)).toBe(99);
    expect(frequencyOf(99)).toBe("daily");
    expect(frequencyOf(52)).toBe("weekly");
    expect(frequencyOf(53)).toBe("daily");
    expect(frequencyOf(366)).toBe("many");
  });
  it("uses the higher column for a higher-risk control", () => {
    expect(requiredSize("daily", "normal", DEFAULT_SETTINGS)).toBe(20);
    expect(requiredSize("daily", "higher", DEFAULT_SETTINGS)).toBe(40);
  });
});

describe("how far a sample must grow after one exception", () => {
  it("matches hypergeometric cases worked by hand", () => {
    // N=10, 10% tolerable: 2 bad items would be too many. P(no bad in n) = (10-n)(9-n)/90 <= 0.10 first at n=7.
    expect(expansionSize(10, 0, 0.1, 0.9)).toBe(7);
    // N=20: 3 bad would be too many. With r=20-n left, P(at most 1 found) = (C(r,3)+C(r,2)(20-r))/1140 <= 0.10 first at r=4.
    expect(expansionSize(20, 1, 0.1, 0.9)).toBe(16);
  });
  it("needs more items for a tighter tolerance or more confidence", () => {
    const base = expansionSize(212, 1, 0.1, 0.9)!;
    expect(expansionSize(212, 1, 0.05, 0.9)!).toBeGreaterThan(base);
    expect(expansionSize(212, 1, 0.1, 0.95)!).toBeGreaterThan(base);
  });
});

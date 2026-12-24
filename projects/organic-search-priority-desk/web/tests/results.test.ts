import { describe, expect, it } from "vitest";
import { calibrate, judge, trend } from "../src/core/results";

describe("did it work", () => {
  const untouched = trend([[100, 120], [200, 260], [1000, 1400]]); // ratios 1.2, 1.3, 1.4
  it("takes the middle of the untouched pages", () => {
    expect(untouched.ratio).toBeCloseTo(1.3);
    expect(untouched.pages).toBe(3);
  });
  // The page had 1,000 clicks. 95% noise band by hand: 2 x sqrt(1000 + T1/1.69 + 114^2), about 240.
  it("up 31% is no effect when untouched pages rose 30%", () => {
    const r = judge(1000, 1310, { low: 200, expected: 400 }, untouched);
    expect(r.effect).toBeCloseTo(7.7, 0);
    expect(r.verdict).toBe("none");
  });
  it("meets, falls short or harms", () => {
    expect(judge(1000, 1950, { low: 300, expected: 600 }, untouched).verdict).toBe("met");
    expect(judge(1000, 1700, { low: 400, expected: 800 }, untouched).verdict).toBe("short");
    expect(judge(1000, 900, { low: 400, expected: 800 }, untouched).verdict).toBe("worse");
  });
  it("does not judge a forecast smaller than normal variation", () => {
    expect(judge(1000, 1350, { low: 20, expected: 40 }, untouched).verdict).toBe("unreadable");
  });
  it("does not judge without enough untouched pages", () => {
    expect(judge(1000, 1950, { low: 300, expected: 600 }, trend([[100, 120]])).verdict).toBe("unreadable");
    expect(trend([[0, 10], [5, 9], [100, 0]]).pages).toBe(0);
  });
});

it("one failed result pulls a 35% success rate to 26%", () => {
  expect(calibrate(0.35, [0])).toBeCloseTo(0.2625);
  expect(calibrate(0.35, [])).toBe(0.35);
  expect(calibrate(0.4, [2, -1])).toBeCloseTo((1.2 + 1 + 0) / 5);
});

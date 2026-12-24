import { describe, expect, it } from "vitest";
import { type CallerSignals, requiredCheck, riskPoints } from "./risk";

const calm: CallerSignals = {
  numberKnown: true, numberHidden: false, callsToday: 1, daysSinceLastCall: 10, failedChecksThisWeek: 0,
};

describe("risk of a caller", () => {
  it("adds points for each signal", () => {
    expect(riskPoints(calm)).toBe(0);
    expect(riskPoints({ ...calm, numberKnown: false })).toBe(2);
    expect(riskPoints({ ...calm, numberHidden: true })).toBe(3);
    expect(riskPoints({ ...calm, callsToday: 5 })).toBe(0);
    expect(riskPoints({ ...calm, callsToday: 6 })).toBe(2);
    expect(riskPoints({ ...calm, daysSinceLastCall: 179 })).toBe(0);
    expect(riskPoints({ ...calm, daysSinceLastCall: 180 })).toBe(1);
    expect(riskPoints({ ...calm, failedChecksThisWeek: 3 })).toBe(6);
    expect(riskPoints({ ...calm, numberKnown: false, numberHidden: true, callsToday: 9 })).toBe(7);
  });

  it("asks for a code from two points, a person from six", () => {
    expect(requiredCheck(calm, false)).toBe("none");
    expect(requiredCheck(calm, true)).toBe("code");
    expect(requiredCheck({ ...calm, daysSinceLastCall: 200 }, false)).toBe("none");
    expect(requiredCheck({ ...calm, numberKnown: false }, false)).toBe("code");
    expect(requiredCheck({ ...calm, numberKnown: false, numberHidden: true }, false)).toBe("code");
    expect(requiredCheck({ ...calm, failedChecksThisWeek: 3 }, false)).toBe("person");
  });
});

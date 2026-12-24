import { describe, expect, it } from "vitest";
import {
  abandonRate, ANSWER_TARGET_MS, answeredInTime, type CallRecord, counts, GOOD_PERCENT, health, serviceLevel,
  SHORT_ABANDON_MS, WATCH_PERCENT,
} from "./service-level";

const records: CallRecord[] = [
  { waitedMs: 4_000, talkedMs: 90_000, abandoned: false },
  { waitedMs: 45_000, talkedMs: 60_000, abandoned: false },
  { waitedMs: 2_000, talkedMs: 0, abandoned: true },
  { waitedMs: 30_000, talkedMs: 0, abandoned: true },
];

describe("service level", () => {
  it("is the share of calls answered in time", () => {
    const counted = records.filter(counts);
    const expected = (counted.filter(answeredInTime).length / counted.length) * 100;
    expect(serviceLevel(records)).toBeCloseTo(expected);
  });

  it("uses the target", () => {
    const call = { waitedMs: ANSWER_TARGET_MS, talkedMs: 1, abandoned: false };
    expect(answeredInTime(call)).toBe(call.waitedMs <= ANSWER_TARGET_MS);
    expect(answeredInTime({ ...call, waitedMs: ANSWER_TARGET_MS + 1 })).toBe(false);
  });

  it("does not count short abandons", () => {
    expect(counts({ waitedMs: SHORT_ABANDON_MS - 1, talkedMs: 0, abandoned: true })).toBe(false);
    expect(counts({ waitedMs: SHORT_ABANDON_MS, talkedMs: 0, abandoned: true })).toBe(true);
  });

  it("reports the abandon rate", () => {
    const counted = records.filter(counts);
    expect(abandonRate(records)).toBe((counted.filter((record) => record.abandoned).length / counted.length) * 100);
    expect(abandonRate([])).toBe(0);
    expect(abandonRate([records[3]!])).toBe(100);
  });

  it("names the health", () => {
    expect(health(GOOD_PERCENT)).toBe("good");
    expect(health(GOOD_PERCENT - 1)).toBe("watch");
    expect(health(WATCH_PERCENT)).toBe("watch");
    expect(health(WATCH_PERCENT - 1)).toBe("bad");
  });
});

import { describe, expect, it } from "vitest";
import { type Batch, type Cell, gap, LogError, moreTrips, outcome, untested, markRate, middle, type Point, readLog, sizes, START_TESTS, writeLog } from "./model";

const p = (size: number, missed: number, worst: number): Point => ({ size, batch: { missed, worst } as Batch });

describe("marks", () => {
  it("asks for enough runs, not only a clean count", () => {
    expect(markRate(0, 300, 0.00994)).toBe("Pass");
    expect(markRate(0, 50, 0.058)).toBe("Not shown yet");
    expect(markRate(1, 300, 0.0157)).toBe("Not shown yet");
    expect(markRate(3, 300, 0.026)).toBe("Fail");
  });
});

describe("gap between tests", () => {
  it("takes the widest stretch and its worst size", () => {
    const found = gap([p(1, 0, 0), p(2, 1, 9), p(3, 0, 0), p(4, 2, 2), p(5, 2, 5), p(6, 1, 3), p(7, 0, 0)])!;
    expect([found.from, found.to, found.worst.size]).toEqual([4, 6, 5]);
  });
  it("is null when nothing is missed", () => expect(gap([p(1, 0, 0)])).toBeNull());
  it("sweeps past both drift tests", () => {
    const s = sizes(0.01, 1, 25);
    expect([s[0], s.at(-1)]).toEqual([0.01, 1]);
    expect(new Set(s).size).toBe(25);
    expect(START_TESTS.filter((t) => t.scenario.fault === 1).map((t) => t.scenario.size)).toEqual([0.02, 0.5]);
  });
});

describe("what is left to test", () => {
  const drift = (size: number) => ({ id: "T9", scenario: { ...START_TESTS[1].scenario, size } });
  const found = gap([p(1, 0, 0), p(2, 3, 5), p(3, 3, 9), p(4, 0, 0)])!;
  it("names the worst size of the gap", () => expect(untested(found, [drift(1)], 1)!.size).toBe(3));
  it("goes on to the next when the worst has a test", () => expect(untested(found, [drift(3)], 1)!.size).toBe(2));
  it("is null when each size of the gap has a test", () => expect(untested(found, [drift(2), drift(3)], 1)).toBeNull());
  it("asks for more trips, never for fewer", () => expect([50, 300, 1000].map(moreTrips)).toEqual([300, 1000, null]));
});

describe("what is said about one trip", () => {
  const run = (missed: boolean, alarmAt: number, ...errors: number[]) =>
    ({ missed, alarmAt, worst: 0, rows: Float64Array.from(errors.flatMap((e, i) => [i, e, 1, alarmAt >= 0 && i >= alarmAt ? 1 : 0])) });
  it.each([
    [run(true, -1, 0, 2, 2), true, "The alarm was missed."],
    [run(true, 2, 0, 2, 2), true, "The alarm came too late."],
    [run(false, 2, 0, 2, 2), true, "The alarm came in time."],
    [run(false, 1, 0, 0.2, 9), true, "The alarm came before the error passed the alert limit."],
    [run(false, 1, 0, 0.2), false, "False alarm: nothing was wrong on this trip."],
    [run(false, -1, 0, 0.2), true, "No alarm, and none was needed."],
    [run(false, -1, 0, -3), true, "The log ends past the alert limit, before the time to alarm ran out. It cannot be judged."],
  ])("%#", (r, fault, says) => expect(outcome(r, 1, fault)).toBe(says));
});

describe("choice of settings", () => {
  const grid = (text: string) => text.split("/").map((l) => [...l].map((c) => (c === "p" ? "pass" : "miss") as Cell));
  it("prefers the middle of the passing area", () => expect(middle(grid("ppp-/ppp-/ppp-/---p"))).toEqual([1, 1]));
  it("says so when nothing passes", () => expect(middle(grid("--/--"))).toBeNull());
});

describe("log from outside", () => {
  it("reads headings, tabs and semicolons, and takes the difference", () => {
    expect([...readLog("time,true,estimated,bound,alarm\n0,10,10.5,1,0\n0.1;11;10;1;1")]).toEqual([0, 0.5, 1, 0, 0.1, -1, 1, 1]);
  });
  it("survives the round trip", () => {
    const rows = Float64Array.from([0.05, 0.25, 0.5, 0, 0.1, -1.5, 0.5, 1]);
    expect([...readLog(writeLog(rows))]).toEqual([...rows]);
  });
  it.each([
    ["", "at least two lines"],
    ["0,1,1,1,0\n1,2,3", "Line 2 has 3 cells"],
    ["words", "Line 1 has 1 cell, not 5"],
    ["0,1,1,1,0\n1,x,1,1,0", "Line 2: the first four"],
    ["0,1,1,1,0\n1,,1,1,0", "Line 2: the first four"],
    ["0,1,1,1,0\n1,1,1,1,maybe", "alarm must be"],
    ["0,1,1,1,0\n0,1,1,1,0", "time must go up"],
  ])("names the line that is wrong: %j", (text, says) => {
    expect(() => readLog(text)).toThrow(LogError);
    expect(() => readLog(text)).toThrow(says);
  });
});

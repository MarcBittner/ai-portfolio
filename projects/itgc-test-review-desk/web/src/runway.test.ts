import { describe, expect, it } from "vitest";
import { runway } from "./runway";
import { DEFAULT_SETTINGS } from "./sampling";

const base = { program: "leavers" as const, count: 74, periodStart: "2026-01-01", periodEnd: "2026-09-30", yearEnd: "2026-12-31",
  today: "2026-10-05", risk: "normal" as const, limitDays: 1, lastException: "2026-08-14", settings: DEFAULT_SETTINGS };

describe("last day a fix can go live", () => {
  it("counts back from year end at the rate the control really runs", () => {
    // 20 leavers at 74 per 273 days take 20*273/74 = 73.8, so 74 days: 19 Oct to 31 Dec inclusive.
    const r = runway({ ...base, fixOn: "2026-10-19" });
    expect(r).toMatchObject({ needed: 20, daysNeeded: 74, latest: "2026-10-19", state: "in-time", available: 20 });
    expect(runway({ ...base, fixOn: "2026-10-20" }).state).toBe("too-late");
  });
  it("says how many items a late fix would leave to retest", () => {
    // 2 Nov to 31 Dec is 60 days, 74*60/273 = 16.3
    expect(runway({ ...base, fixOn: "2026-11-02" })).toMatchObject({ state: "too-late", available: 16 });
  });
  it("holds a very busy control to the minimum running time", () => {
    // 25 items at 2730 per 273 days take 3 days, the 30 day floor wins: 2 Dec to 31 Dec.
    expect(runway({ ...base, count: 2730, fixOn: "2026-11-02" })).toMatchObject({ daysNeeded: 30, latest: "2026-12-02" });
  });
  it("needs two whole quarterly reviews, so a fix in October is already too late", () => {
    // Reviews are due 30 days after quarter end: 30 Apr, 30 Jul, 30 Oct. The fourth falls in January.
    const r = runway({ ...base, program: "reviews", count: 3, limitDays: 30, fixOn: "2026-10-10" });
    expect(r).toMatchObject({ needed: 2, available: 1, latest: "2026-07-30", state: "closed" });
  });
  it("refuses a fix date the evidence contradicts", () => {
    expect(runway({ ...base, fixOn: "2026-08-01" }).state).toBe("contradicted");
  });
});

it("never calls a fix in time when too few reviews are left for the retest", () => {
  const settings = { ...DEFAULT_SETTINGS, sizes: { ...DEFAULT_SETTINGS.sizes, quarterly: [20, 20] as [number, number] } };
  const r = runway({ program: "reviews", count: 3, periodStart: "2026-01-01", periodEnd: "2026-09-30", yearEnd: "2026-12-31", today: "2026-10-05",
    fixOn: "2024-01-01", risk: "normal", limitDays: 30, lastException: null, settings });
  expect(r.available).toBeLessThan(r.needed);
  expect(r.state).not.toBe("in-time");
});

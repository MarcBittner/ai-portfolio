import { describe, expect, it } from "vitest";
import type { Rule, Totals } from "./types";
import { headline, isPreset, PRESETS, readNumber, readSaved, signed, weekOf, weeksOf } from "./view";

const rule: Rule = {
  failed: true, reruns: "excuse", flicker_percent: 25, unproven: false, scope: "changed", teams_off: [],
  hold_hours: 6, sev1_hours: 80, done: [],
};

describe("view", () => {
  it("keeps empty weeks in the timeline, also over a new year", () => {
    expect(weeksOf([{ date: "2027-01-05" }, { date: "2026-12-16" }])).toEqual(["2026-12-14", "2026-12-21", "2026-12-28", "2027-01-04"]);
    expect(weekOf("2026-12-20")).toBe("2026-12-14");
    expect(weeksOf([])).toEqual([]);
  });

  it("folds weeks without a release when the export spans years", () => {
    expect(weeksOf([{ date: "2020-01-01" }, { date: "2026-12-16" }])).toHaveLength(2);
  });

  it("does not take a half typed number", () => {
    expect(readNumber("", 0, 10)).toBeNull();
    expect(readNumber("1e", 0, 10)).toBeNull();
    expect(readNumber("11", 0, 10)).toBeNull();
    expect(readNumber("2,5", 0, 10)).toBe(2.5);
  });

  it("knows which preset is in use", () => {
    expect(PRESETS.filter((p) => isPreset(rule, p.rule)).map((p) => p.name)).toEqual(["Excuse noisy tests"]);
  });

  it("drops saved work it cannot use", () => {
    expect(readSaved(null)).toBeNull();
    expect(readSaved('{"tables":{}}')).toBeNull();
    const work = { tables: { releases: "", results: "", escapes: "" }, rule, costs: { days: 1 } };
    expect(readSaved(JSON.stringify(work))?.rule.flicker_percent).toBe(25);
  });

  it("writes the headline and signs", () => {
    expect(headline({ stopped: 1, escapes: 1, good_held: 0, good: 9 } as Totals)).toBe(
      "This rule would have stopped 1 of 1 escaped defect and held 0 of 9 good releases for nothing.");
    expect([signed(4), signed(-4), signed(0)]).toEqual(["+4", "−4", "0"]);
  });
});

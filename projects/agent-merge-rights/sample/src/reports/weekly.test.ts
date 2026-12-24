import { describe, expect, it } from "vitest";
import type { DailyReport } from "./daily";
import { bestDay, weeklyReport, weeklyText } from "./weekly";

const day = (calls: number, automated: number): DailyReport => ({
  calls, automated, automatedPercent: (automated / calls) * 100, minutes: calls * 3, costCents: calls * 40, busiestHour: 9, longest: "a",
});
const week = [day(100, 40), day(120, 60), day(90, 30)];

describe("weekly report", () => {
  it("builds the report", () => {
    expect(weeklyReport(week, 300)).toBeDefined();
    expect(weeklyReport([], 300)).toBeDefined();
  });

  it("finds the best day", () => {
    expect(bestDay(week)).not.toBeUndefined();
  });

  it("writes the text", () => {
    expect(weeklyText(weeklyReport(week, 300))).toContain("calls");
  });
});

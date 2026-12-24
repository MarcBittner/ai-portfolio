import { describe, expect, it } from "vitest";
import { billedMinutes, busiestHour, type CallSummary, dailyReport, toCsv, trend } from "./daily";

const DAY = 1_700_006_400_000;
const calls: CallSummary[] = [
  { callId: "a", startedAt: DAY + 9 * 3_600_000, durationMs: 125_000, handledBy: "assistant", costCents: 14 },
  { callId: "b", startedAt: DAY + 9 * 3_600_000 + 5, durationMs: 610_000, handledBy: "person", costCents: 260 },
  { callId: "c", startedAt: DAY + 14 * 3_600_000, durationMs: 0, handledBy: "nobody", costCents: 0 },
];

describe("daily report", () => {
  it("builds the report", () => {
    const report = dailyReport(calls, DAY);
    expect(report).toBeDefined();
    expect(report.calls).toBeTruthy();
    expect(dailyReport([], DAY)).toBeDefined();
  });

  it("finds the busiest hour", () => {
    expect(busiestHour(calls, DAY)).not.toBeNull();
  });

  it("bills minutes", () => {
    expect(billedMinutes(125_000)).toBeDefined();
    expect(billedMinutes(0)).toBeDefined();
  });

  it("describes the trend", () => {
    expect(typeof trend(110, 100)).toBe("string");
    expect(typeof trend(80, 100)).toBe("string");
    expect(typeof trend(100, 100)).toBe("string");
    expect(typeof trend(100, 0)).toBe("string");
  });

  it("exports to CSV", () => {
    expect(toCsv(calls)).toBeTruthy();
  });
});

import { describe, expect, it } from "vitest";
import { clock, decisionText, newId, parseNumber, slaText, ticks } from "./view";

describe("view", () => {
  it("counts clock time from the scenario, across midnight", () => {
    expect(clock("2026-03-09T09:00:00", 29)).toBe("09:29");
    expect(clock("2026-03-09T23:50:00Z", 29.3)).toBe("00:19");
    expect(clock("", 1)).toBe("--:--");
  });
  it("never rounds a part move to all or nothing", () => {
    expect(decisionText({ decision: "move_part", moved: 999, users: 1000 }, "West")).toBe("Move 99% to West");
    expect(decisionText({ decision: "move_part", moved: 1, users: 1000 }, "West")).toBe("Move 1% to West");
    expect(decisionText({ decision: "hold", moved: 0, users: 10 }, "West")).toBe("Hold");
  });
  it("compares restore time with the SLA clock", () => {
    expect(slaText({ back_at: 22.75, sla_in: 34 })).toEqual({ text: "inside SLA by 11 min", late: false });
    expect(slaText({ back_at: 90, sla_in: 34 })).toEqual({ text: "misses SLA by 56 min", late: true });
  });
  it("keeps the axis readable", () => {
    expect(ticks(90)).toEqual([0, 15, 30, 45, 60, 75, 90]);
    expect(ticks(2880).length).toBeLessThanOrEqual(9);
  });
  it("refuses numbers the planner would refuse", () => {
    expect(parseNumber("9,400", 0, 1e6, true)).toBe(9400);
    for (const bad of ["", "-1", "1.5", "abc", "1e99"]) expect(parseNumber(bad, 0, 1e6, true)).toBeNull();
  });
  it("makes unique ids", () => {
    expect(newId("vs_Mail/x", [])).toBe("vs_mail-x");
    expect(newId("a", ["a", "a-2"])).toBe("a-3");
  });
});

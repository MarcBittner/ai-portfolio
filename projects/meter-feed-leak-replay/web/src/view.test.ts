import { describe, expect, it } from "vitest";
import type { Alarm, Result } from "./types";
import { headline, path, registerLabel, useLabel } from "./view";

const alarm = (meter_id: string, start: number, cause: Alarm["cause"]) =>
  ({ meter_id, start, end: start + 10, at: start + 5, cause }) as Alarm;

const result = {
  production: [alarm("a", 0, "gap"), alarm("a", 100, "water")],
  rebuilt: { alarms: [alarm("a", 100, "water"), alarm("b", 100, "water")], blind: [{}], held_by_plan: [], quality: { rows: 9 } },
} as unknown as Result;

describe("headline", () => {
  it("does not give the verdict away before the rebuild", () => {
    expect(headline(result, false)).toBe("2 valve closures. Which were water?");
  });
  it("counts water, bad data, missed leaks and blind meters", () => {
    expect(headline(result, true)).toBe("1 water, 1 bad data, 1 leak missed, 1 meter blind.");
  });
});

describe("headline without closures", () => {
  const quiet = (rows: number) =>
    ({ production: [], rebuilt: { alarms: [], blind: [], held_by_plan: [], quality: { rows } } }) as unknown as Result;
  it("says so in words, not as zero water", () => {
    expect(headline(quiet(9), true)).toBe("No valve closures.");
    expect(headline(quiet(0), true)).toBe("No row could be read.");
  });
});

describe("button labels", () => {
  it("name the meter and the duration they act on", () => {
    expect(registerLabel("EL-9120")).toBe("Register EL-9120 and replay");
    expect(useLabel(45)).toBe("Use 45 minutes");
  });
});

describe("path", () => {
  it("breaks where nothing is known and clips what is off the scale", () => {
    expect(path([[50, false], null, [900, false]], 100)).toBe("M0.0 52.0H333.3M666.7 4.0H1000.0");
  });
});

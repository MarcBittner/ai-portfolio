import { describe, expect, it } from "vitest";
import type { Call, FillBar } from "./types";
import { between, lanes, long, pct, plus, weeks } from "./view";

const fill = (day: string, supply: number): FillBar => ({ rx: "1", drug: "a", day, supply, from: day, to: day });

describe("dates", () => {
  it("counts whole days across the clock change", () => {
    expect(between("2026-10-20", "2026-11-05")).toBe(16);
    expect(plus("2026-12-31", 1)).toBe("2027-01-01");
    expect(long("2026-10-12")).toBe("Mon 12 Oct");
  });
});

it("does not round a miss up to a pass", () => {
  expect(pct(79.96)).toBe("79.9%");
  expect(pct(80)).toBe("80.0%");
});

it("gives an early refill its own line, and reuses the line after", () => {
  const l = lanes([fill("2026-01-01", 30), fill("2026-01-21", 30), fill("2026-02-20", 30)]);
  expect(l.map((x) => x.lane)).toEqual([0, 1, 0]);
  expect(l[0].until).toBe("2026-01-30");
});

it("counts deadlines per week and keeps empty weeks", () => {
  const call = (d: string) => ({ measures: [{ last_refill: d }] }) as unknown as Call;
  expect(weeks([call("2026-10-14"), call("2026-10-18"), call("2026-10-27")], "2026-10-14")).toEqual([
    { start: "2026-10-12", count: 2 }, { start: "2026-10-19", count: 0 }, { start: "2026-10-26", count: 1 },
  ]);
});

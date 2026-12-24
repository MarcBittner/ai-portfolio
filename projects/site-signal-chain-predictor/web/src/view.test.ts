import { describe, expect, it } from "vitest";
import type { Signal } from "./types";
import { chain, change, counted } from "./view";

const signal = (id: string, kind: string, status: Signal["status"]): Signal =>
  ({ id, kind, status, date: "2026-01-01", source: "", place: "", detail: "", new: false });

describe("chain", () => {
  it("lights a step only from counted evidence", () => {
    const steps = chain([signal("R1", "listing", "echo"), signal("R2", "company_sale", "counted"),
      signal("R3", "preapplication", "retracted")], []);
    expect(steps.filter((s) => s.records.length).map((s) => [s.label, s.records])).toEqual([["Sold", ["R2"]]]);
  });
  it("shows one buyer only when a link exists", () => {
    const steps = chain([], [{ agent: "a", lots: ["1", "2"], records: ["R1", "R2"], points: 45 }]);
    expect(steps.find((s) => s.label === "One buyer")?.records).toEqual(["R1", "R2"]);
  });
});

describe("summaries", () => {
  it("counts events, not records", () => {
    expect(counted([signal("R1", "listing", "counted"), signal("R2", "listing", "echo")])).toBe(1);
  });
  it("says which way the score moved", () => {
    expect(change(null, 78)).toBe("");
    expect(change(78, 50)).toBe("Down 28 from last week's 78");
    expect(change(50, 91)).toBe("Up 41 from last week's 50");
    expect(change(52, 52)).toBe("Same as last week");
  });
});

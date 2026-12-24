import { describe, expect, it } from "vitest";
import type { Signal } from "./types";
import { addressOf, chain, change, list, placeOf, tally, workedOut } from "./view";

const signal = (id: string, kind: string, status: Signal["status"]): Signal =>
  ({ id, kind, status, date: "2026-01-01", source: "", place: "", detail: "", new: false, agent: null, agent_companies: null });

describe("chain", () => {
  it("lights a step only from counted evidence", () => {
    const steps = chain([signal("R1", "listing", "echo"), signal("R2", "company_sale", "counted"),
      signal("R3", "preapplication", "retracted")], []);
    expect(steps.filter((s) => s.records.length).map((s) => [s.label, s.records])).toEqual([["Sold", ["R2"]]]);
  });
  it("shows a shared agent only when a link exists", () => {
    const steps = chain([], [{ agent: "a", lots: ["1", "2"], records: ["R1", "R2"], companies: 2, points: 45 }]);
    expect(steps.find((s) => s.label === "Shared agent")?.records).toEqual(["R1", "R2"]);
  });
});

describe("summaries", () => {
  it("counts events, not records", () => {
    const twice = [signal("R1", "listing", "counted"), signal("R2", "listing", "echo")];
    expect(tally(twice)).toBe("2 records, but only 1 event counts.");
    expect(tally([signal("R1", "listing", "counted"), signal("R2", "sale", "counted")])).toBe("2 records, and all of them count.");
    expect(tally([...twice, signal("R3", "sale", "counted")])).toBe("3 records, but only 2 events count.");
  });
  it("says which way the score moved", () => {
    expect(change(null, 78)).toBe("");
    expect(change(78, 50)).toBe("Down 28 from last week's 78.");
    expect(change(50, 91)).toBe("Up 41 from last week's 50.");
    expect(change(52, 52)).toBe("Same as last week.");
  });
});

describe("the sum behind a score", () => {
  it("can be redone by hand", () => {
    const counted = [8, 15, 20, 30, 8].map((points, i) => ({ ...signal(`R${i + 1}`, "listing", "counted"), points }));
    const ignored = { ...signal("R9", "listing", "echo"), points: 90 };
    const link = { agent: "a", lots: ["1", "2"], records: [], companies: 2, points: 45 };
    expect(workedOut([...counted, ignored], [link])).toEqual({
      sum: "100 × 0.92 (R1) × 0.85 (R2) × 0.80 (R3) × 0.70 (R4) × 0.92 (R5) × 0.55 (shared agent)", left: "22.2", score: 78,
    });
  });
});

describe("the place in the address", () => {
  const sites = ["quarry", "elm"];
  it("survives a reload", () => {
    for (const place of [{ site: "elm", week: null }, { site: "quarry", week: 2 }]) {
      expect(placeOf(addressOf(place), sites, 2)).toEqual(place);
    }
  });
  it("falls back to the start when the address makes no sense", () => {
    for (const search of ["", "?site=nowhere&week=9", "?week=-1", "?week=x"]) {
      expect(placeOf(search, sites, 2)).toEqual({ site: "quarry", week: null });
    }
  });
});

it("lists lots as a person would", () => {
  expect([list(["14"]), list(["14", "16"]), list(["14", "16", "18"])]).toEqual(["14", "14 and 16", "14, 16 and 18"]);
});

import { describe, expect, it } from "vitest";
import type { Result, Row } from "./types";
import { explain, grid, nextStep, problems } from "./view";

const row = (over: Partial<Row>): Row => ({
  nav_date: "2026-11-03", fund: "A", asset_class: "X", nav_per_share: 10, prior_nav: 10, distribution: 0, benchmark_level: 100,
  prior_level: 100, fund_move_bps: 0, benchmark_move_bps: 0, difference_bps: 0, tolerance_bps: 50, result: "pass",
  reason: "within tolerance", known_error: null, outcome: "pass", ...over,
});
const result = (missed: number, steps: number, ask: number, verdict = "not ready") => ({
  counts: { missed, passed_untested: 0 }, plan: { steps: Array(steps).fill({}) },
  gate: { verdict, questions: Array(ask).fill({ status: "ask" }) },
}) as unknown as Result;

describe("next step", () => {
  it("leads from the missed error to the files", () => {
    expect(nextStep(result(3, 4, 0), false)).toBe("look");
    expect(nextStep(result(3, 4, 0), true)).toBe("apply");
    expect(nextStep(result(0, 0, 4), true)).toBe("agree");
    expect(nextStep(result(0, 0, 0, "ready"), true)).toBe("files");
  });
  it("says so when no setting helps", () => expect(nextStep(result(1, 0, 0), true)).toBe("stuck"));
});

describe("explain", () => {
  const missing = { reason: "input missing", difference_bps: null };
  it("names the input and the day that is missing", () => {
    expect(explain(row({ ...missing, benchmark_level: null }))).toContain("no benchmark level for this day");
    expect(explain(row({ ...missing, prior_level: null }))).toContain("no benchmark level for the day before");
    expect(explain(row({ ...missing, nav_per_share: null }))).toContain("no NAV for this day");
    expect(explain(row({ ...missing, prior_nav: null, result: "not tested" }))).toContain("a person looks");
  });
  it("does not blame a NAV that is there", () =>
    expect(explain(row({ ...missing, prior_nav: null, benchmark_level: null }))).toContain("no NAV for the day before"));
  it("mentions a distribution on a false alarm", () =>
    expect(explain(row({ outcome: "false alarm", reason: "over tolerance", distribution: 0.1 }))).toContain("distribution"));
});

it("puts missed errors before false alarms and keeps gaps in the grid", () => {
  const rows = [row({ outcome: "false alarm", nav_date: "2026-11-02" }), row({ outcome: "missed" }), row({ fund: "B" })];
  expect(problems(rows).map((r) => r.outcome)).toEqual(["missed", "false alarm"]);
  const silent = row({ outcome: "missed", reason: "input missing", known_error: "x", nav_date: "2026-11-20" });
  expect(problems([...rows, silent])[0]).toBe(silent);
  const g = grid(rows);
  expect(g.days).toHaveLength(2);
  expect(g.funds[1].cells.get("2026-11-02")).toBeUndefined();
});

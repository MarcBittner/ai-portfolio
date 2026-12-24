import { expect, test } from "vitest";
import type { Analysis, Change, Row } from "./types";
import { axisEnd, bare, bars, headline, seconds, toggle } from "./view";

const cap = (ms: number, journey: string | null): Change => ({ kind: "timeout", step: "a/x", ms, journey });

test("a new value for the same setting replaces the old one", () => {
  const plan = toggle([cap(3000, "J")], cap(2000, "J"));
  expect(plan).toEqual([cap(2000, "J")]);
  expect(toggle(plan, cap(2000, null))).toHaveLength(2);
  expect(toggle(plan, cap(2000, "J"))).toEqual([]);
});

test("labels are not sent back", () => {
  const named = { kind: "early", step: "a/x", label: "Start", team: "T" } as Change;
  expect(bare(named)).toEqual({ kind: "early", step: "a/x" });
});

test("the headline claims green teams only when every budget is kept", () => {
  const a = (inside: boolean, ok = false) => ({
    today: [{ name: "Check", ok, time: ok ? "holds" : "misses" }],
    steps: [{ budget_ms: 5, inside_budget: inside }, { budget_ms: null, inside_budget: false }],
  }) as unknown as Analysis;
  expect(headline(a(true))).toContain("every team is inside its budget");
  expect(headline(a(false))).not.toContain("inside");
  expect(headline(a(true, true))).toContain("keeps its promise");
});

test("bars stay on the axis", () => {
  const row = { start: 50, end: 300, waited: [[50, 100]] } as unknown as Row;
  expect(bars(row, 200)).toEqual({ whole: { left: 25, width: 75 }, waited: [{ left: 25, width: 25 }] });
  expect([axisEnd(14100), axisEnd(8000), axisEnd(0)]).toEqual([15000, 8000, 1]);
});

test("seconds read the same as in the record", () => {
  expect([seconds(3250), seconds(8000), seconds(90)]).toEqual(["3.25 s", "8 s", "0.09 s"]);
});

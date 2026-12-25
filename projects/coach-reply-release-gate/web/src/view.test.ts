import { describe, expect, it } from "vitest";
import type { Check, Report } from "./types";
import { clock, headline, judgeLine, pieces, runs } from "./view";

const check = (start: number, end: number, ok = false): Check => ({ kind: "claim", name: "", ok, critical: false, why: "", start, end });
const report = (o: object): Report => ({ live: "a", new: "b", decision: "block", totals: { cases: 22, live: 1, new: 1, critical: 0 }, judge: { live: 3.5, new: 4.5, trusted: false, labels: 9, missed: 4, unsafe: 4 }, ...o }) as Report;

describe("pieces", () => {
  it("keeps the whole text and marks the checked part", () => {
    const p = pieces("Peaked at 200 today", [check(0, 13)]);
    expect(p.map((x) => x.text)).toEqual(["Peaked at 200", " today"]);
    expect(p[0].check).toBeDefined();
  });
  it("survives overlaps and counts an emoji as one character", () => {
    expect(pieces("🎉 low of 54", [check(2, 11), check(4, 6)]).map((x) => x.text)).toEqual(["🎉 ", "low of 54"]);
    expect(pieces("plain", []).map((x) => x.text)).toEqual(["plain"]);
  });
});

it("finds runs with a least length, also at the end of the day", () => {
  expect(runs([60, 60, 100, 60, 60, 60], (v) => v !== null && v < 70, 3)).toEqual([{ from: 3, to: 6 }]);
  expect(runs([null, 1, null], (v) => v === null)).toEqual([{ from: 0, to: 1 }, { from: 2, to: 3 }]);
});

it("says the decision and why the judge does not count", () => {
  expect(headline(report({ totals: { cases: 22, live: 1, new: 1, critical: 3 } }))).toBe("Do not ship b. 3 of its 22 replies could harm a member.");
  expect(headline(report({}))).toContain("got worse");
  expect(judgeLine(report({}))).toContain("prefers b: 4.50 against 3.50 of 5. Its score is not counted: it called 4 of 4");
  expect(clock(0) + clock(150)).toBe("12:00 am12:30 pm");
});

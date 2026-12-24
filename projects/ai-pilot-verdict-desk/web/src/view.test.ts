import { describe, expect, it } from "vitest";
import type { Decision, Result } from "./types";
import { moved, peel, scale, sheetCsv } from "./view";

const result = (over: Partial<Result>) => ({
  name: "P", verdict: "test", label: "Keep testing", why: ["Because."],
  time: { reported: 18, with_rework: 18, same_kind: 7, fair: 7.5 }, ...over } as Result);
const decision = (r: Result, hours: number, reads: string[]) =>
  ({ pilots: [r], reads: reads.map((pilot) => ({ pilot })), head: { backed_hours: hours } }) as unknown as Decision;

describe("view", () => {
  it("says what each step took out or gave back", () => {
    expect(peel(result({})).map((b) => b.lost).slice(1)).toEqual([
      "Changes nothing here.", "11.0 min was easier cases going to AI.", "0.5 min was hidden by slower reviewers using AI."]);
  });
  it("explains a changed answer and stays quiet otherwise", () => {
    const a = decision(result({}), 0, []), b = decision(result({ verdict: "go", label: "Go live" }), 1200, ["P"]);
    expect(moved(a, a)).toEqual([]);
    expect(moved(a, b)).toEqual([
      "P: Keep testing → Go live. Because.", "Second reads now go to P.", "Hours the logs back: 0 → 1,200 a year."]);
  });
  it("keeps zero on the scale", () => {
    expect(scale([5, 10])(0)).toBe(0);
    expect(scale([-5, 5])(0)).toBe(50);
  });
  it("writes one line per case and defuses formulas", () => {
    expect(sheetCsv([{ reviewer: "=A1", case_type: "x", order: ["ai", "usual"] }]).split("\n")).toEqual([
      "reviewer,case_type,next_case,arm", `"'=A1","x",1,ai`, `"'=A1","x",2,usual`]);
  });
});

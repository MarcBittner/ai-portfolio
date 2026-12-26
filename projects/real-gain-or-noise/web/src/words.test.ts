import { expect, test } from "vitest";
import type { Result } from "./api.ts";
import { euro, gap, nextStep, signed, under } from "./words.ts";

const base = {
  headline: "", raw: {}, raw_best: null, evidence: {} as Result["evidence"],
  approaches: [{ name: "A", right: 91.4, total: 0.6585 }] as Result["approaches"],
  advice: { pick: "A", status: "pilot", others: [], level: 99.2, clean_cases_needed: 48,
    open: [{ key: "critical", text: "0 critical in 135, limit 2%", state: "open", need: "could be as many as 2.7%" }] },
} as Result;

test("money keeps its sign and a range reads from low to high", () => {
  expect([euro(-2231, 0), signed(0.0688), euro(0)]).toEqual(["−€2,231", "+€0.07", "€0.00"]);
  expect(gap(0.07, 0.36)).toBe("−€0.29 to +€0.43");
  expect(gap(1, null)).toBe("+€1.00");
});

test("a pilot says what would settle it", () => {
  expect(nextStep(base)).toEqual([
    "0 critical in 135, limit 2%: not proven, it could be as many as 2.7%. 48 more cases without a further critical mistake would settle it."]);
  expect(nextStep({ ...base, advice: { ...base.advice, clean_cases_needed: null } })[0]).toContain("No test of a sensible size");
});

test("the line under the headline follows the state", () => {
  expect(under(base, 4)).toContain("€0.66 a case");
  expect(under({ ...base, advice: { ...base.advice, status: "score" } }, 1)).toContain("3 of 4 checks still to run");
  expect(under({ ...base, advice: { ...base.advice, status: "none", pick: null } }, 4)).toContain("misses at least one limit");
});

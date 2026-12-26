import { expect, it } from "vitest";
import type { Checked, Sentence } from "./api";
import { gapRows, outdated, pieces, ready, record, verdict } from "./view";

const s = (text: string, level: Sentence["level"], findings: Partial<Sentence["findings"][0]>[] = []): Sentence =>
  ({ text, level, measures: [], findings: findings.map((f) => ({ level: "wrong", kind: "value", text: "t", said: "", start: 0, end: 1, cell: "", ...f })) });
const c = (sentences: Sentence[], extra: Partial<Checked> = {}): Checked => {
  const count = { ok: 0, wrong: 0, unclear: 0, none: 0 };
  sentences.forEach((x) => count[x.level]++);
  return { sentences, left_out: [], count, ready: false, cells: [], arms: [], ...extra };
};

it("marks the words a finding points at, and the worse finding wins", () => {
  expect(pieces(s("ab 12 😀 34", "wrong", [{ start: 3, end: 5, level: "ok" }, { start: 8, end: 10 }, { start: 4, end: 5 }]))).toEqual([
    { text: "ab ", level: undefined }, { text: "1", level: "ok" }, { text: "2", level: "wrong" }, { text: " 😀 ", level: undefined }, { text: "34", level: "wrong" }]);
  expect(pieces(s("ab", "unclear", [{ start: -1, end: -1 }]))).toEqual([{ text: "ab", level: undefined }]);
});

it("counts what stands in the way", () => {
  const gaps = [{ measure: "Death", arm: "A", cells: [], text: "patients 0" }, { measure: "Death", arm: "B", cells: [], text: "patients 0" }];
  expect(verdict(c([s("a", "wrong"), s("b", "none"), s("c", "ok")], { left_out: gaps }))).toBe("1 of 3 sentences goes against the tables, 1 needs a person, 1 required result is missing.");
  expect(gapRows(gaps)).toEqual([{ measure: "Death", arms: ["A", "B"], text: "A: patients 0; B: patients 0" }]);
  expect(verdict(c([]))).toBe("There is no text to check.");
});

it("calls a sentence out of date only when it was right before", () => {
  const before = c([s("was right", "ok"), s("was wrong", "wrong")]);
  expect([...outdated(before, c([s("was right", "wrong"), s("was wrong", "wrong"), s("new", "wrong")]))]).toEqual(["was right"]);
  expect(outdated(null, before).size).toBe(0);
});

it("is ready only when a person has checked what the tables cannot settle", () => {
  const r = c([s("A.", "ok"), s("B.", "unclear")]);
  expect(ready(r, new Set())).toBe(false);
  expect(ready(r, new Set(["B."]))).toBe(true);
  expect(verdict(r, new Set(["B."]))).toBe("1 sentence agrees with the tables, you checked 1 yourself, and no required result is missing.");
  expect(record(r, 0.05, new Set(["B."]))).toContain("2. CHECKED BY A PERSON: B.");
  expect(ready(c([s("A.", "wrong")]), new Set(["A."]))).toBe(false);
  expect(ready(c([]), new Set())).toBe(false);
});

it("writes a record with a line for each sentence", () => {
  expect(record(c([s("A.", "wrong", [{}, {}]), s("B.", "none")]), 0.05)).toContain("1. WRONG: A.\n   - t\n2. FOR A PERSON: B.\n   - No number");
});

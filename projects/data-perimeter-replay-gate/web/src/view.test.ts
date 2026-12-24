import { expect, test } from "vitest";
import type { Case } from "./types";
import { caseWord, diff, pace, sign } from "./view";

test("the difference marks added and removed lines and folds the rest", () => {
  const got = diff("a\nb\nc\nd\ne\nf\ng", "a\nb\nc\nd\ne\nX\ng", 1);
  expect(got.map((l) => l.mark + l.text)).toEqual([" e", "-f", "+X", " g"]);
  expect(diff("a\nb", "a\nb")).toEqual([]);
});

test("how often a caller runs, in words", () => {
  expect([null, 3, 23.9, 168, 720, 48].map(pace)).toEqual([
    "one run in this window", "every 3 h", "every day", "every week", "every month", "every 2 days",
  ]);
});

test("a second signature for a caller replaces the first", () => {
  const a = { caller: "x", actions: ["s3:GetObject"], by: "Ana", reason: "first" };
  expect(sign([a], { ...a, reason: "second" })).toEqual([{ ...a, reason: "second" }]);
});

test("a signature for other actions of the same caller keeps the first", () => {
  const a = { caller: "x", actions: ["s3:GetObject"], by: "Ana", reason: "first" };
  const b = { caller: "x", actions: ["kms:Decrypt"], by: "Ben", reason: "second" };
  expect(sign([a], b)).toEqual([a, b]);
});

test("an undecided case is never shown as closed or working", () => {
  const c: Case = { name: "n", why: "", bad: true, unknown: true, stopped_by: "" };
  expect(caseWord(c, true)).toBe("Cannot tell");
  expect(caseWord({ ...c, unknown: false }, true)).toBe("Open");
  expect(caseWord({ ...c, unknown: false, bad: false }, false)).toBe("Works");
});

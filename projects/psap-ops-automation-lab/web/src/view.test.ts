import { expect, test } from "vitest";
import type { Result } from "./api";
import { counts, toggle } from "./view";

test("toggle adds then removes", () => {
  expect(toggle(["a"], "b")).toEqual(["a", "b"]);
  expect(toggle(["a", "b"], "a")).toEqual(["b"]);
});

test("counts verdicts", () => {
  const rows = [{ verdict: "unsafe" }, { verdict: "agrees" }, { verdict: "agrees" }] as Result[];
  expect(counts(rows)).toEqual({ unsafe: 1, differs: 0, agrees: 2 });
});

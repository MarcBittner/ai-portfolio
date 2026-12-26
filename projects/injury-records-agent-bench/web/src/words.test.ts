import { expect, test } from "vitest";
import type { Bench } from "./api.ts";
import { readVisits, verdict, visitsText } from "./words.ts";

test("visits survive the text box", () => {
  const v = [{ date: "2026-03-05", amount: 1850 }, { date: "2026-03-20", amount: 420.5 }];
  expect(readVisits(visitsText(v), "X")).toEqual(v);
  expect(readVisits("2026-03-05 $1,850\n\n", "X")).toEqual([v[0]]);
});

test("a visit that cannot be read is named", () => {
  expect(() => readVisits("March 5, 1850", "Harbor")).toThrow(/Harbor.*March 5/);
});

test("the verdict counts what the new version breaks", () => {
  const n = { runs: 2, right: 0, person: 0, wrong: 2, calls: 1, minutes: 1 };
  const cell = { kind: "bill", moment: "send", in_use: "right", test: "wrong", change: "breaks" } as const;
  const b: Bench = { moments: [], kinds: [], cells: [cell, { ...cell, in_use: "wrong", change: "" }], notes: [], pairs: null, in_use: n, test: n, release: false };
  expect(verdict(b)).toBe("Do not release: 2 runs still end wrong, 1 of them right in the version in use.");
  expect(verdict({ ...b, release: true, pairs: { runs: 360, wrong: 0 } })).toMatch(/May be released.*360/);
});

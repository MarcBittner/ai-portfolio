import { expect, test } from "vitest";
import type { Bench } from "./api.ts";
import { fits, readVisits, verdict, visitsText } from "./words.ts";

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
  expect(verdict(b)).toBe("Do not release: 2 runs end wrong. This version breaks 1 that ends right in the version in use.");
  expect(verdict({ ...b, release: true, pairs: { runs: 360, wrong: 0 } })).toMatch(/May be released.*360/);
});

test("a test whose bill or step is gone from the case does not fit any more", () => {
  const p = { name: "Harbor", channel: "fax", days: 1, visits: [{ date: "2026-03-05", amount: 1 }] } as const;
  const c = { client: "X", accident: "2026-03-01", providers: [{ ...p, visits: [...p.visits] }], corrected_accident: "2026-03-01", corrected_bill: 1,
    extra_provider: { ...p, name: "Y", visits: [] } };
  const bill = { moment: "send", changes: [{ type: "bill", provider: "harbor" }] };
  expect(fits(c, bill)).toBe(true);
  expect(fits({ ...c, providers: [{ ...p, name: "Other", visits: [...p.visits] }] }, bill)).toBe(false);
  expect(fits(c, { moment: "ask:1", changes: [{ type: "withdrawn" }] })).toBe(false);
});

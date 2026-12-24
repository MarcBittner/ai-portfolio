import { expect, test } from "vitest";
import { dateOf, daysUntil, iso, read } from "./data";
import { sample } from "./sample";

test("working days skip weekends in both directions", () => {
  // 15 June 2026 is a Monday.
  expect(iso(dateOf("2026-06-15", 1))).toBe("2026-06-15");
  expect(iso(dateOf("2026-06-15", 6))).toBe("2026-06-22");
  expect(daysUntil("2026-06-15", "2026-06-19")).toBe(5);
  expect(daysUntil("2026-06-15", "2026-06-21")).toBe(5);
  expect(daysUntil("2026-06-15", "2026-06-01")).toBe(0);
  for (const n of [1, 5, 35, 50]) expect(daysUntil("2026-06-15", iso(dateOf("2026-06-15", n)))).toBe(n);
});

test("the sample passes its own check", () => {
  expect(read(JSON.stringify(sample))).toEqual({ team: sample });
});

test("a wrong team is refused with the place named", () => {
  const broken: [string, (t: any) => void, string][] = [
    ["circle of names", (t) => { t.people[1].name = "Ira"; }, "Two people have the name Ira"],
    ["unknown need", (t) => { t.tasks[0].needs = ["nope"]; }, "Replace the chart library: it needs nope"],
    ["text for days", (t) => { t.tasks[0].days = "7"; }, "days must be between"],
    ["short history", (t) => { t.history.length = 7; }, "at least 8"],
    ["bad date", (t) => { t.today = "2026-13-45"; }, "today must be"],
    ["day that is not in the month", (t) => { t.today = "2026-02-31"; }, "today must be"],
    ["promise past the plan", (t) => { t.projects[0].promised = 130; }, "from 1 to 129"],
    ["promise before the start", (t) => { t.projects[0].promised = 0; }, "from 1 to 129"],
    ["null person", (t) => { t.people[0] = null; }, "people must be"],
  ];
  for (const [, edit, says] of broken) {
    const t = structuredClone(sample); edit(t);
    expect(read(JSON.stringify(t))).toMatchObject({ error: expect.stringContaining(says) });
  }
  expect(read("[]")).toEqual({ error: "The team must be one JSON object." });
  expect(read("{")).toEqual({ error: "This is not valid JSON." });
});

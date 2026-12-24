import { expect, test } from "vitest";
import type { Row, Wave } from "./types";
import { changed, day, firstOpen, headline, scriptWarning, stoppedAt, writtenTitle } from "./view";

const wave = (over: Partial<Wave>): Wave => ({
  number: 2, name: "Staff", date: "2027-01-16", verdict: "GO", reasons: [], stops: [], strays: [], works: [], checks: [], rules_left: 0,
  doors: { tried: 0, open: 0, list: [] }, ...over,
});
const row = { key: "a", evidence: { kind: "seen", text: "", days: [], sessions: 0 }, traces: [] } as Row;

test("the headline follows the verdict", () => {
  expect(headline(wave({ verdict: "HOLD", stops: [row, row] }))).toBe("Wave 2 would stop 2 services. Do not cut over.");
  expect(headline(wave({ verdict: "HOLD" }))).toBe("Wave 2 is not ready.");
  expect(headline(wave({ verdict: "DECIDE", strays: [row] }))).toContain("1 connection still needs your decision");
  expect(headline(wave({}))).toBe("Wave 2 can go. No listed service stops.");
});

test("the script of a wave that cannot go says so", () => {
  expect(scriptWarning(wave({}))).toBe("");
  expect(scriptWarning(wave({ verdict: "HOLD", stops: [row] }))).toBe("Do not run this yet: wave 2 would stop 1 service.");
  expect(scriptWarning(wave({ verdict: "WAITS", reasons: ["wave 1 has to go first"] }))).toContain("wave 1 has to go first");
});

test("moved rules are not called written", () => {
  expect(writtenTitle([{ moved: false }, { moved: false }, { moved: true }], 2)).toBe("2 rules written and 1 rule moved in the draft for wave 2");
  expect(writtenTitle([{ moved: true }], 2)).toBe("1 rule moved in the draft for wave 2");
  expect(writtenTitle([], 3)).toBe("No rule to write for wave 3");
});

test("a date is the same day in every time zone", () => expect(day("2027-01-16")).toBe("Sat, Jan 16"));

test("the page opens on the first wave that cannot go", () => {
  expect(firstOpen([wave({ number: 1 }), wave({ number: 2, verdict: "HOLD" }), wave({ number: 3, verdict: "HOLD" })])).toBe(2);
  expect(firstOpen([wave({ number: 1 })])).toBe(1);
});

test("a path without hops has no route", () => expect(stoppedAt(row)).toBe("no route"));

test("changed files are named, removed ones too", () => expect(changed({ a: "1", b: "1" }, { a: "2", c: "1" })).toEqual(["a", "c", "b"]));

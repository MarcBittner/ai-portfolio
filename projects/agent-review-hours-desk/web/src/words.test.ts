import { expect, test } from "vitest";
import type { Answer, AreaRow, Desk, Sample, TestRun } from "./types.ts";
import { addHours, count, hoursLabel, listed, nextStep, sayDate, switchLabel, withRun, worked, wouldTake } from "./words.ts";

const run = { areas: { "Web audio": { caught: 5, missed: 1, false_alarms: 0 } } } as unknown as TestRun;
const area: AreaRow = {
  name: "Web audio", repair_days: 3, always: false, stories: 24, defects: 6, caught: 5, missed: 1, tested: 6,
  defect_rate: 7 / 26, miss_rate: 2 / 8, hidden: 0.0843, days: 0.253, word: true, needed: 0,
};

test("a second run replaces the rows of the first and leaves other versions alone", () => {
  const head = "version,area,caught,missed,false_alarms\n4,Installer,1,1,0\n";
  const once = withRun(head, "5", run);
  expect(once).toBe(`${head}5,Web audio,5,1,0\n`);
  expect(withRun(once, "5", run)).toBe(once);
});

test("the shown arithmetic uses the counts of the row", () => {
  const lines = worked(area).join(" ");
  expect(lines).toContain("(6 + 1) / (24 + 2) = 27%");
  expect(lines).toContain("(1 + 1) / (6 + 2) = 25%");
  expect(lines).toContain("8.4% x 3 = 0.25 days");
  expect(worked({ ...area, caught: 0, missed: 0, miss_rate: 0.5 })[1]).toContain("no record");
});

test("what an area still needs", () => {
  expect(wouldTake(area)).toBe("Its word is enough.");
  expect(wouldTake({ ...area, word: false, needed: 1 })).toBe("1 more known bug caught without a miss.");
  expect(wouldTake({ ...area, word: false, needed: 93 })).toContain("Keep a person here");
  expect(wouldTake({ ...area, word: false, always: true, needed: null })).toContain("always a person");
});

test("the next step follows the state", () => {
  const s = { next_version: "5" } as Sample;
  const d = { version: "4", own: false, run: null } as unknown as Desk;
  const a = { missing: { "DSP lead": 1 }, people: [{ name: "DSP lead", hours: 4 }, { name: "Web lead", hours: 2 }] } as unknown as Answer;
  expect(nextStep(d, a, s)).toBe("switch");
  expect(nextStep({ ...d, version: "5" }, a, s)).toBe("test");
  expect(nextStep({ ...d, version: "5", run }, a, s)).toBe("hours");
  expect(nextStep({ ...d, version: "5", run }, { ...a, missing: null }, s)).toBe("update");
  expect(nextStep({ ...d, own: true }, { ...a, missing: {} }, s)).toBe("update");
  expect(addHours(a)).toEqual({ "DSP lead": 5 });
});

test("the buttons say what they do", () => {
  expect(switchLabel("5")).toBe("Switch to agent version 5");
  expect(hoursLabel({ "DSP lead": 1 })).toBe("Add 1 hour for DSP lead");
  expect(hoursLabel({ "DSP lead": 1.5, "QE lead": 2 })).toBe("Add 1.5 hours for DSP lead and 2 hours for QE lead");
});

test("small words", () => {
  expect(count(1, "hour")).toBe("1 hour");
  expect(count(1.5, "hour")).toBe("1.5 hours");
  expect(listed(["a", "b", "c"])).toBe("a, b and c");
  expect(sayDate("2027-01-11")).toBe("Monday 11 January 2027");
});

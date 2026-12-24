import { expect, test } from "vitest";
import type { Ring, Row, Verdict } from "./types";
import { axis, dayName, headline, nextDay, position, short, worstFirst } from "./view";

const ring = (promised: string | null, actual: string | null, verdict: Verdict, minutesOff = 0): Ring => ({
  alarmId: "a", promised, actual, verdict, minutesOff, words: "", covered: false,
});
const row = (thing: string, state: Row["state"], ...rings: Ring[]) => ({ thing, state, rings }) as unknown as Row;

test("the axis holds every ring, asked and real", () => {
  const a = axis([row("x", "WRONG", ring("05:15", "06:30", "LATE", 75)), row("y", "WRONG", ring("08:50", null, "SILENT"))]);
  expect(a).toEqual({ from: 4, to: 10 });
  expect(position("04:00", a)).toBe(0);
  expect(position("07:00", a)).toBe(50);
});

test("an empty night still has an axis", () => {
  expect(axis([])).toEqual({ from: 5, to: 9 });
});

test("the worst wake-up comes first, silence before any delay", () => {
  expect(worstFirst([
    row("right", "RIGHT", ring("06:00", "06:00", "ON_TIME")),
    row("early", "WRONG", ring("06:00", "05:00", "EARLY", -60)),
    row("silent", "WRONG", ring("06:00", null, "SILENT")),
    row("late", "WRONG", ring("06:00", "07:30", "LATE", 90)),
    row("none", "NOTHING_DUE"),
  ])).toEqual(["silent", "late", "early", "right", "none"]);
});

test("words", () => {
  expect(short(ring("06:00", "05:00", "EARLY", -60))).toBe("60 min early");
  const s = { due: 19, wrong: 10, covered: 0, wrongButSynced: 7, behindButRight: 2, waiting: 0 };
  expect(headline(s, "Sunday")).toBe("10 of 19 wake-ups will go wrong on Sunday.");
  expect(headline({ ...s, wrong: 0, covered: 1 }, "Sunday")).toBe("Every one of the 19 wake-ups on Sunday is taken care of. 1 of them has a phone alert standing in.");
  expect(headline({ ...s, due: 0, wrong: 0 }, "Sunday")).toBe("No wake-up is due on Sunday.");
});

test("the morning after the last day of a month", () => {
  expect(nextDay("2027-02-28")).toBe("2027-03-01");
  expect(dayName("2027-03-14")).toBe("Sunday 14 March");
});

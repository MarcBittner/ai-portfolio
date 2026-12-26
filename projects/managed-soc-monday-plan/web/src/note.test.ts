import { describe, expect, it } from "vitest";
import { findPlan } from "./find.ts";
import { callFirst, clockCause, mondayNote, planExpiry, renewalAtRisk, sayHours } from "./note.ts";
import { readBook } from "./parse.ts";
import { checkReplay, Week } from "./plan.ts";
import { SAMPLE, SAMPLE_WEEK } from "./sample.ts";
import { DEFAULTS } from "./types.ts";

const book = readBook(SAMPLE).book!;
const week = new Week(book, DEFAULTS, SAMPLE_WEEK);

describe("the clocks", () => {
  it("names the change that opened the empty hour", () => {
    expect(clockCause(week, week.evaluate())).toBe(
      "The clocks changed on 1 Nov. Shifts that run on IST now start 1 hour earlier on the Eastern clock, and 06:00 to 07:00 ET is left with nobody on shift.");
  });

  it("says nothing when no hour is empty", () => {
    const october = new Week(book, DEFAULTS, "2026-10-19");
    expect(clockCause(october, october.evaluate())).toBeNull();
  });

  it("warns that the moved shift has to go back in March", async () => {
    const { best } = (await findPlan(week, async () => true))!;
    const expiry = planExpiry(week, best)!;
    expect(expiry.date).toBe("2027-03-14");
    expect(expiry.text).toContain("23:00 to 24:00 ET with nobody on shift");
    expect(expiry.text).toContain("Put the shift back");
  });

  it("joins hours that touch", () => {
    expect(sayHours([5, 6, 12])).toBe("05:00 to 07:00 and 12:00 to 13:00");
  });
});

describe("the calls and the note", () => {
  it("puts the earliest renewal first and leaves out clients that got their contract", () => {
    const calls = callFirst(book);
    expect(calls.map((c) => c.client.name)).toEqual(["Marlbrook Health Plan", "Kestrel Bay Medical Center", "Fernhollow Regional Hospital", "Ashcombe Community Hospitals"]);
    // 31 Jan is 76 days and 15 Feb 91 days after 16 Nov.
    expect(renewalAtRisk(book, SAMPLE_WEEK)).toBe(41_000);
    expect(renewalAtRisk(book, "2026-11-23")).toBe(70_000);
  });

  it("does not call a failing plan a decision", () => {
    const now = week.evaluate();
    const chosen = week.evaluate({ ...now.plan, night: "on-call" });
    const parts = { week, now, stress: null, match: checkReplay(book, DEFAULTS), usual: [] };
    expect(mondayNote({ ...parts, chosen: now })).toContain("No change is chosen yet.");
    expect(mondayNote({ ...parts, chosen })).toContain("does not meet every contract yet");
  });
});

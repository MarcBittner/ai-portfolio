import { describe, expect, it } from "vitest";
import { advise, applyFix } from "./advise";
import { evidence } from "./evidence";
import { meets, replay } from "./replay";
import { SUMMER, WINTER, busier, otherSeason, sampleDesk, sampleLog } from "./sample";
import { deskFaults, fromCsv, toCsv } from "./table";
import { note, share, worstHole } from "./words";

const log = sampleLog(), desk = sampleDesk();
const base = replay(desk, log);
const first = advise(desk, log);
const after = first.plan!.fixes.reduce(applyFix, desk);

describe("the sample story", () => {
  it("misses the target although 99% of all alerts are on time", () => {
    expect(deskFaults(desk)).toEqual([]);
    expect([base.late.critical, base.count.critical]).toEqual([16, 216]);
    expect(base.late).toEqual({ critical: 16, high: 36, medium: 1, low: 0 });
    expect(1 - 53 / base.byPeople).toBeGreaterThan(0.99);
  });
  it("points at the meeting that empties the queue", () => {
    const h = worstHole(base, desk, log)!;
    // 10:30 to 12:00 in India is 05:00 to 06:30 UTC.
    expect(h).toMatchObject({ from: 300, site: "India", weekend: false });
    expect(h.causes[0]).toBe('"Patch deadline review" takes 3 people in India off the queue from 05:00 to 06:30 UTC.');
    expect(h.causes.at(-1)).toBe("For part of this time nobody watches the queue.");
  });
  it("closes the hole with two free changes", () => {
    expect(first.plan).toMatchObject({ meets: true, cost: 0 });
    expect(first.plan!.fixes.map((f) => f.kind).sort()).toEqual(["shift", "work"]);
  });
  it("leaves no time without anybody on the queue when that costs nothing more", () => {
    // Before: 90 minutes on each of 20 weekdays.
    expect(base.empty).toBe(1800);
    expect(replay(after, log).empty).toBe(0);
    expect(first.plan!.empty).toBe(0);
    // Mexico only 30 minutes earlier also meets the targets, with 12:00 to 12:30 UTC empty on 20 weekdays.
    const worse = applyFix(applyFix(desk, { kind: "work", id: "patch", start: 17.5 * 60 }), { kind: "shift", id: "mx", by: -30 });
    expect([meets(replay(worse, log), worse), replay(worse, log).empty]).toEqual([true, 600]);
    expect(note(worse, replay(worse, log), log, null, null, null, [], true)).toContain("nobody is on the queue for 10 hours of these 28 days");
  });
  it("switches the season for a log from any time of the year", () => {
    expect(["2026-11-02", "2026-01-15", "2026-07-20", "2026-04-02"].map((clocks) => otherSeason({ ...desk, clocks }))).toEqual([SUMMER, SUMMER, WINTER, WINTER]);
  });
  it("breaks again when the US clocks change, and names the gap", () => {
    const summer = { ...after, clocks: SUMMER };
    const r = replay(summer, log);
    expect(meets(r, summer)).toBe(false);
    expect(worstHole(r, summer, log)!.causes).toEqual(expect.arrayContaining(["US evening ends at 03:30 UTC.", "India day starts at 04:30 UTC."]));
    expect(advise(summer, log).plan!.fixes).toEqual([{ kind: "shift", id: "us", by: 60 }]);
  });
  it("turns to the agent when half as many alerts come on top, and prices the way without it", () => {
    const a = advise(after, busier(log), log);
    expect(a.plan!.fixes.some((f) => f.kind === "agent")).toBe(true);
    expect(a.plan!.missed).toBeGreaterThan(0);
    expect(a.people!.fixes.some((f) => f.kind === "agent")).toBe(false);
    expect(a.people!.fixes.map((f) => f.kind)).toEqual(["hire", "hire", "hire"]);
    expect([a.plan!.cost, a.people!.cost, a.people!.meets]).toEqual([23_339, 272_000, false]);
  });
  it("says in the note when the way without the agent still misses the targets", () => {
    const d = after, l = busier(log), a = advise(d, l, log);
    const t = note(d, replay(d, l), l, null, a.plan, a.people, [], false);
    expect(t.split("Without the agent:")[1]).toContain("The targets are still missed.");
  });
  it("names no worst time when the late alerts are spread over the day", () => {
    expect(worstHole(replay(after, busier(log)), after, busier(log))).toBeNull();
    expect(worstHole(replay(after, log), after, log)).toMatchObject({ late: 1, all: 1 });
  });
  it("writes the assumptions, the changes made and the agent's misses into the note", () => {
    const d = { ...after, agentRules: ["Login burst on the web shop"] }, r = replay(d, log);
    const t = note(d, r, log, null, null, null, [], true, ["Half again as many alerts"]);
    expect(t).toContain("This replay assumes:\n- Half again as many alerts");
    expect(t).toContain("3 of them were real");
    expect(r.missed).toBe(3);
  });
  it("rounds neither a miss away nor a single success to nothing", () => {
    expect([share(0.9999), share(0.0003), share(0), share(1)]).toEqual(["99.9%", "<0.1%", "0%", "100%"]);
  });
  it("does not count copied alerts as proof", () => {
    const rules = (l: typeof log) => evidence(l, 0.01).filter((e) => e.allowed).map((e) => e.rule);
    expect(rules(log)).not.toContain("Sign-in from two countries");
    // The copies alone would push it over the line.
    expect(rules(busier(log))).toContain("Sign-in from two countries");
    expect(advise(after, busier(log), log).singles.some((s) => s.fix.kind === "agent" && s.fix.rule === "Sign-in from two countries")).toBe(false);
  });
  it("writes a note without gaps", () => {
    const t = note(desk, base, log, worstHole(base, desk, log), first.plan, first.people, evidence(log, 0.01), false);
    expect(t).toContain("16 of 216");
    expect(t).not.toMatch(/undefined|NaN|null|Infinity/);
  });
});

describe("a pasted log", () => {
  it("survives the way out and back", () => expect(fromCsv(toCsv(log))).toEqual({ log, errors: [] }));
  it("reads offsets, and takes a time without a zone as UTC", () => {
    const l = fromCsv("time,rule,severity,minutes,real\n2026-11-02 10:00+05:30,A,high,5,no\n2026-11-02T04:00,B,low,5,yes").log!;
    expect(l.alerts.map((a) => [a.rule, a.at])).toEqual([["B", 240], ["A", 270]]);
  });
  it("names the line of each fault", () => {
    const { errors } = fromCsv("time,rule,severity,minutes,real,agent\nyesterday,A,high,5,no,\n2026-11-02T04:00Z,A,urgent,5,no,\n2026-11-02T04:00Z,A,high,0,no,");
    expect(errors.map((e) => e.slice(0, 7))).toEqual(["Line 2:", "Line 3:", "Line 4:"]);
  });
  it("refuses text that is no log, an empty one and one that is too long", () => {
    expect(fromCsv("hello").errors[0]).toContain("must name the columns");
    expect(fromCsv(" ").errors).toEqual(["Paste a log first."]);
    expect(fromCsv("time,rule,severity,minutes,real\n2026-01-01T00:00Z,A,low,5,no\n2026-06-01T00:00Z,A,low,5,no").errors[0]).toContain("152 days");
  });
  it("names an empty number once, without blaming the meeting too", () => {
    expect(deskFaults({ ...desk, shifts: [{ ...desk.shifts[0], weekday: NaN }, ...desk.shifts.slice(1)] })).toHaveLength(1);
  });
  it("refuses a meeting outside working hours and an unknown time zone", () => {
    expect(deskFaults({ ...desk, work: [{ ...desk.work[0], start: 0 }] })[0]).toContain("no shift in India");
    expect(deskFaults({ ...desk, sites: [{ ...desk.sites[0], zone: "Mars/Base" }, ...desk.sites.slice(1)] })[0]).toContain("no time zone");
  });
});

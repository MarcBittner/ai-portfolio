import { describe, expect, it } from "vitest";
import { DEFAULT_RULES, type Commitment, type Person, type Plan, type Start } from "./model";
import { sharedHours } from "./time";
import { runTeam } from "./team";
import { planTeam, whyNot } from "./planner";

/** Round numbers that can be followed on paper; the page starts with slower ones. */
const RULES = { ...DEFAULT_RULES, buddyWeeks: 8, rampWeeks: 16, interviewLoad: 1 };
const MONDAY = "2027-01-04";
const person = (id: string, over: Partial<Person> = {}): Person => ({
  id, team: "T", role: "engineer", level: "senior", place: "Denver", cleared: true, leaves: null, ...over,
});
const start = (id: string, week: number, over: Partial<Start> = {}): Start => ({
  id, team: "T", role: "engineer", level: "mid", place: "Denver", cleared: true, week, signed: false, ...over,
});
const work = (effort: number, due: number, over: Partial<Commitment> = {}): Commitment => ({
  id: "C1", name: "Work", team: "T", due, effort, cleared: false, held: true, ...over,
});
const make = (over: Partial<Plan>): Plan => ({
  monday: MONDAY, targetWeek: 52, teams: [{ name: "T", upkeep: 0 }],
  people: [person("M", { role: "manager" }), person("S1"), person("S2")],
  starts: [], commitments: [], rules: RULES, ...over,
});
const finish = (p: Plan) => runTeam(p, "T", p.starts).forecasts[0].finish;

describe("shared working hours, 9 to 5 local", () => {
  it("knows the pairs worked out on paper", () => {
    expect(sharedHours("San Juan", "Honolulu", MONDAY)).toBe(2);
    expect(sharedHours("Guam", "Honolulu", MONDAY)).toBe(4);
    expect(sharedHours("Guam", "Los Angeles", MONDAY)).toBe(2);
    expect(sharedHours("New York", "Los Angeles", MONDAY)).toBe(5);
  });
  it("loses an hour between San Juan and Anchorage when the clocks change", () => {
    expect(sharedHours("San Juan", "Anchorage", "2027-11-01")).toBe(4);
    expect(sharedHours("San Juan", "Anchorage", "2027-11-08")).toBe(3);
  });
});

describe("forecast", () => {
  // Two engineers alone do 2 a week. With one signed start in week 0 the team does
  // 1.75 in weeks 0-3, 2.0 in 4-7, 2.5 in 8-11, 2.75 in 12-15, 3.0 after.
  const joined = [start("R1", 0, { signed: true })];
  it("a new start delays work that is due soon", () => {
    expect(finish(make({ commitments: [work(14, 10)] }))).toBe(6);
    expect(finish(make({ commitments: [work(14, 10)], starts: joined }))).toBe(7);
  });
  it("breaks even at ten weeks and helps after that", () => {
    expect(finish(make({ commitments: [work(20, 10)], starts: joined }))).toBe(9);
    expect(finish(make({ commitments: [work(30, 20)] }))).toBe(14);
    expect(finish(make({ commitments: [work(30, 20)], starts: joined }))).toBe(13);
  });
  it("the headcount sheet counts a start as a full engineer at once", () => {
    const p = make({ commitments: [work(14, 10)], starts: joined });
    expect(runTeam(p, "T", p.starts).forecasts[0].sheetFinish).toBe(4);
  });
  it("takes interview time from the team before an open start", () => {
    // Start in week 12: interviews in weeks 4-7 cost 1 engineer-week. 16 is 8 weeks alone.
    expect(finish(make({ commitments: [work(16, 10)] }))).toBe(7);
    expect(finish(make({ commitments: [work(16, 10)], starts: [start("R1", 12)] }))).toBe(8);
  });
  it("takes upkeep off the top", () => {
    expect(finish(make({ teams: [{ name: "T", upkeep: 1 }], commitments: [work(14, 10)] }))).toBe(13);
  });
  it("keeps people without a clearance off cleared work until it arrives", () => {
    const people = [person("M", { role: "manager" }), person("S1"), person("S2", { cleared: false })];
    expect(finish(make({ people, commitments: [work(14, 20, { cleared: true })] }))).toBe(13);
    expect(finish(make({ people, commitments: [work(14, 20)] }))).toBe(6);
    // Waits 20 weeks: S1 alone does 20 less 8 weeks at a quarter = 18 by the end of week 19, then 2 a week.
    const late = [start("R1", 0, { signed: true, cleared: false })];
    const one = [person("M", { role: "manager" }), person("S1")];
    expect(finish(make({ people: one, starts: late, commitments: [work(22, 30, { cleared: true })] }))).toBe(21);
  });
  it("works in order of due date and never uses the same week twice", () => {
    const p = make({ commitments: [work(10, 20, { id: "late" }), work(10, 6, { id: "soon" })] });
    const f = runTeam(p, "T", []).forecasts;
    expect(f.map((x) => [x.id, x.finish])).toEqual([["soon", 4], ["late", 9]]);
  });
  it("loses a person from the week they leave", () => {
    const people = [person("M", { role: "manager" }), person("S1"), person("S2", { leaves: 4 })];
    expect(finish(make({ people, commitments: [work(14, 20)] }))).toBe(9);
  });
  it("says so when work never finishes", () => {
    expect(finish(make({ teams: [{ name: "T", upkeep: 2 }], commitments: [work(1, 5)] }))).toBeNull();
  });
});

describe("buddies", () => {
  const one = [person("M", { role: "manager" }), person("S1")];
  const lonely = (p: Plan) => runTeam(p, "T", p.starts).noBuddy;
  it("a senior takes one new person at a time for eight weeks", () => {
    expect(lonely(make({ people: one, starts: [start("A", 12), start("B", 19)] }))).toEqual(["B"]);
    expect(lonely(make({ people: one, starts: [start("A", 12), start("B", 20)] }))).toEqual([]);
  });
  it("saves the only buddy who can cover Guam for the Guam start", () => {
    const people = [person("M", { role: "manager" }), person("H", { place: "Honolulu" }), person("N", { place: "New York" })];
    const starts = [start("A", 12, { place: "Anchorage" }), start("G", 13, { place: "Guam" })];
    const t = runTeam(make({ people, starts }), "T", starts);
    expect(t.buddies).toEqual({ A: "N", G: "H" });
  });
  it("refuses a pair that the clock change will break halfway", () => {
    const people = [person("M", { role: "manager" }), person("S1", { place: "Anchorage" })];
    // Week 36 is 13 Sep and ends before 8 Nov; week 37 runs one week past it.
    expect(lonely(make({ people, starts: [start("P", 36, { place: "San Juan" })] }))).toEqual([]);
    expect(lonely(make({ people, starts: [start("P", 37, { place: "San Juan" })] }))).toEqual(["P"]);
  });
  it("a senior start becomes a buddy after the ramp", () => {
    const starts = [start("A", 12, { level: "senior" }), start("B", 28), start("C", 28)];
    expect(lonely(make({ people: one, starts }))).toEqual([]);
    expect(lonely(make({ people: one, starts: [starts[0], start("B", 27), start("C", 27)] }))).toHaveLength(1);
  });
});

describe("reports per manager", () => {
  const people = [person("M", { role: "manager" }), ...Array.from({ length: 8 }, (_, i) => person(`S${i}`))];
  it("a ninth report is over the limit until a second manager has settled", () => {
    const p = make({ people, starts: [start("M2", 14, { role: "manager" }), start("A", 16)] });
    const t = runTeam(p, "T", p.starts);
    expect(t.overWeeks).toBe(2);
    expect(t.weeks[17].reports).toBe(9);
    expect(t.weeks[17].room).toBe(8);
    expect(t.weeks[18].room).toBe(16);
  });
});

describe("planner", () => {
  const one = [person("M", { role: "manager" }), person("S1")];
  it("moves the second start to the first week a buddy is free, and says who was busy", () => {
    const p = make({ people: one, starts: [start("A", 14), start("B", 14)] });
    const r = planTeam(p, "T", true);
    expect(r.starts.map((s) => s.week).sort()).toEqual([14, 22]);
    const moved = r.starts.find((s) => s.week === 22)!;
    const why = whyNot(p, "T", r.starts, moved.id, 14, true);
    expect(why.map((w) => w.kind)).toEqual(["buddy"]);
    expect(why[0].text).toContain("S1");
  });
  it("never moves a signed start, even when it breaks a rule", () => {
    const p = make({ people: one, starts: [start("A", 2, { signed: true }), start("B", 3, { signed: true })] });
    const r = planTeam(p, "T", true);
    expect(r.starts.map((s) => s.week)).toEqual([2, 3]);
    expect(runTeam(p, "T", r.starts).noBuddy).toHaveLength(1);
  });
  it("does not start anyone sooner than it takes to hire them", () => {
    const r = planTeam(make({ starts: [start("A", 3)] }), "T", true);
    expect(r.starts[0].week).toBe(12);
  });
  it("holds a date by moving a start, and lets it slip when the date is released", () => {
    // 32 is 16 weeks for two. A start in week 12 costs 1 for interviews and 0.25 a week.
    const held = make({ commitments: [work(32, 15)], starts: [start("A", 12)] });
    const kept = planTeam(held, "T", true);
    expect(runTeam(held, "T", kept.starts).forecasts[0].finish).toBe(15);
    expect(kept.starts[0].week).toBe(24);
    expect(whyNot(held, "T", kept.starts, "A", 12, true).map((w) => w.kind)).toEqual(["date"]);
    const free = make({ commitments: [work(32, 15, { held: false })], starts: [start("A", 12)] });
    expect(planTeam(free, "T", true).starts[0].week).toBe(12);
  });
  it("brings a manager forward when that makes room for more people", () => {
    const people = [person("M", { role: "manager" }), ...Array.from({ length: 8 }, (_, i) => person(`S${i}`))];
    const p = make({ people, starts: [start("M2", 50, { role: "manager" }), ...[14, 15, 16, 17].map((w) => start(`A${w}`, w))] });
    const r = planTeam(p, "T", true);
    expect(r.starts.filter((s) => s.week <= 52)).toHaveLength(5);
    expect(runTeam(p, "T", r.starts).overWeeks).toBe(0);
    expect(r.starts.find((s) => s.id === "M2")!.week).toBeLessThan(50);
  });
});

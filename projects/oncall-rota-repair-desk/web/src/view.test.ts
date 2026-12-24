import { describe, expect, it } from "vitest";
import { planIsUnusable, Refused } from "./api";
import type { Check, Engineer, Plan } from "./types";
import { agreementSheet, days, holder, marks, nextSkill, put, range, removeApp, removePerson, rotaCsv, setWeeks, skill, teamSheet, verdict } from "./view";

const ann: Engineer = {
  name: "Ann", employment: "employee", zone: "America/Toronto", canFix: ["Payroll"], learning: ["Portal"], readyFromWeek: {}, window: "any", maxWeeks: 2,
  maxNightWeeks: 1, hoursLimit: 160, supportHours: 0, projectHours: 0, standbyPerWeek: 0, hourlyRate: 0, loadBefore: 0, onCallWeekBefore: false,
  away: [{ from: "2027-03-08", to: "2027-03-12" }],
};
const app = (name: string, responseMinutes: number) => ({ name, client: "Elm", stack: "", responseMinutes, dayCalls: 1, nightCalls: 1, hoursPerCall: 1 });
const plan: Plan = {
  start: "2027-03-01", weeks: 1, deskZone: "America/New_York", handoverTime: "08:00", handoverZone: "America/New_York", budget: 0, lockedWeeks: 0, team: [ann],
  apps: [app("Payroll", 15), app("Portal", 0)], rota: [{ day: { primary: "Ann", secondary: null }, night: { primary: null, secondary: null } }],
};
const check = (findings: Check["findings"], emptySeats = 0): Check => ({ findings, people: [], cover: [], cost: 0, budget: 0, holes: 0, emptySeats });
const finding = (...seats: [number, number, number][]) => ({ code: "X", title: "", detail: "", holes: 0, seats: seats.map(([week, band, role]) => ({ week, band, role })) });

describe("rota view", () => {
  it("numbers each seat with the findings that touch it", () => {
    const m = marks(check([finding([0, 0, 0], [0, 0, 1]), finding([0, 0, 1])]));
    expect(m.get("0.0.0")).toEqual([1]);
    expect(m.get("0.0.1")).toEqual([1, 2]);
  });

  it("never calls a rota sound while something breaks", () => {
    expect(verdict(plan, check([]))).toContain("holds");
    expect(verdict(plan, check([finding([0, 0, 0])]))).toContain("looks full. Publish it and 1 thing breaks");
    expect(verdict(plan, check([finding([0, 0, 0]), finding([0, 1, 0])], 2))).toContain("2 seats empty");
  });

  it("writes a range across a month end", () => {
    expect(range("2027-03-01", 0, 27)).toBe("1 to 28 March");
    expect(range("2027-03-29", 0, 6, true)).toBe("29 Mar to 4 Apr");
  });

  it("changes one seat only", () => {
    const rota = put(plan.rota, { week: 0, band: 1, role: 1 }, "Ann");
    expect(holder(rota, { week: 0, band: 1, role: 1 })).toBe("Ann");
    expect(holder(plan.rota, { week: 0, band: 1, role: 1 })).toBeNull();
  });

  it("takes a removed person off the rota and a removed app out of the skills", () => {
    expect(removePerson(plan, "Ann").rota[0].day.primary).toBeNull();
    expect(removeApp(plan, "Payroll").team[0].canFix).toEqual([]);
    expect(setWeeks(plan, 2).rota).toHaveLength(2);
  });

  it("walks a skill from none to shadowing to can fix", () => {
    const steps = [ann];
    for (let i = 0; i < 3; i++) steps.push(nextSkill(steps[i], "Portal"));
    expect(steps.map((e) => skill(e, "Portal"))).toEqual(["shadowing", "fixes", "no", "shadowing"]);
  });

  it("writes sheets the import can read, and a file that runs no formulas", () => {
    expect(teamSheet(plan).split("\n")[1]).toContain("2027-03-08..2027-03-12");
    expect(agreementSheet(plan)).toContain("business hours");
    expect(rotaCsv({ ...plan, rota: put(plan.rota, { week: 0, band: 0, role: 0 }, "=cmd") })).toContain(`"'=cmd"`);
  });

  it("keeps a saved plan when the server is asleep or busy, and drops it only when the plan is refused", () => {
    for (const status of [0, 429, 500, 503]) expect(planIsUnusable(new Refused(["x"], status))).toBe(false);
    expect(planIsUnusable(new Refused(["x"], 422))).toBe(true);
  });

  it("writes leave as days, also across a month end", () => {
    expect(days("2027-03-09", "2027-03-12")).toBe("9 to 12 March");
    expect(days("2027-03-09", "2027-03-09")).toBe("9 March");
    expect(days("2027-03-30", "2027-04-02")).toBe("30 March to 2 April");
  });
});

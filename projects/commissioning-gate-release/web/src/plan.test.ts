import { describe, expect, it } from "vitest";
import { gatewayReload, small } from "./fixture";
import { certificateValues, compareValues, makePlan } from "./plan";
import { reason } from "./text";
import type { Data } from "./types";

const held = (): Data => ({ ...small(), changes: [gatewayReload] });
const second = (d: Data): Data => {
  d.gates.push({ ...d.gates[0], id: "G2", name: "Gate two", date: "2027-01-22" });
  d.parts.push({ gate: "G2", id: "Q1", what: "", lane: "PLC", behind: "", address: "" });
  d.points.push({ ...d.points[0], gate: "G2", on: "Q1" });
  d.tests.push({ gate: "G2", id: "T1", name: "", hours: 1, after: [], needs: ["A.KW"] });
  d.people.push({ id: "Bob", home: "G2", hours: 1, certified: [{ lane: "PLC", since: "" }], training: [], sendTo: "" });
  return d;
};

describe("go, split or move, by hand", () => {
  it("goes when all that is needed is proven", () => {
    expect(makePlan(small()).gates[0]).toMatchObject({ mode: "go", cost: 0, lateDays: 0 });
  });

  it("inside the notice it splits: 6 hours at 1 a day is ready on Tuesday 19", () => {
    const g = makePlan(held()).gates[0];
    // Room A is 3 hours and fits before Thursday. 5000 + 7 blocked hours x 1000 + 3 days x 2000.
    expect(g).toMatchObject({ mode: "split", firstTests: ["T1"], readyDate: "2027-01-19", lateDays: 3, cost: 18000 });
    // 5000 + 9 x 1000 + 3 x 2000
    expect(g.options.find((o) => o.mode === "move")!.cost).toBe(20000);
    // Found on the day: the work starts on Thursday, so it is 6 days late.
    expect(g.asReported).toBe(5000 + 9000 + 12000);
  });

  it("outside the notice moving costs only the late days", () => {
    const d = held(); d.gates[0].noticeDays = 3;
    expect(makePlan(d).gates[0]).toMatchObject({ mode: "move", cost: 6000, readyDate: "2027-01-19" });
  });

  it("keeps the date when a compare leaves 2 hours", () => {
    const d = held(); d.changes = [{ ...gatewayReload, compare: true }];
    expect(makePlan(d).gates[0]).toMatchObject({ mode: "work", cost: 0, lateDays: 0, readyDate: "2027-01-14" });
  });

  it("sends a second person when the days saved are worth the trip", () => {
    const d = second(held());
    d.people.push({ ...d.people[2], id: "Cal", sendTo: "G2" });
    const plan = makePlan(d);
    // Ann n days, Bob n-1: 6 hours are done after 4 days, 1 day late. 5000 + 7000 + 2000 + 1000 travel.
    expect(plan.total).toBe(15000);
    expect(plan.people.find((p) => p.person.id === "Bob")).toMatchObject({ at: "G1", travels: true });
    expect(plan.people.reduce((n, p) => n + (p.work.PLC ?? 0), 0)).toBeCloseTo(6);
  });

  it("a person pinned by the manager stays, and the plan costs more", () => {
    const d = second(held()); d.people[2].sendTo = "G2";
    expect(makePlan(d).total).toBe(18000);
  });

  it("a proven gate still needs somebody certified on site to run its tests", () => {
    const d = second(small());
    expect(makePlan(d).total).toBe(0);
    d.people[2].sendTo = "G1";
    const plan = makePlan(d);
    // Bob is pinned to G1, so Ann travels to run gate two: two trips.
    expect(plan.people.find((p) => p.person.id === "Ann")!.at).toBe("G2");
    expect(plan.total).toBe(2000);
    d.people[0].sendTo = "G1";
    expect(makePlan(d).gates[1]).toMatchObject({ mode: "move", readyDate: null, noRunner: true });
  });

  it("a trainee works at half pace, and only beside a certified person", () => {
    const d = held(); d.people[1].hours = 2;
    // 1 + 2 x 0.5 = 2 hours a day: ready after 3 days.
    expect(makePlan(d).gates[0]).toMatchObject({ mode: "work", lateDays: 0 });
    d.people[0].hours = 0;
    const g = makePlan(d).gates[0];
    expect(g).toMatchObject({ readyDate: null, asReportedCapped: true });
    expect(reason(g)).toContain("The cost counts late days up to 60 working days from today.");
  });

  it("prices a certificate by the plan it makes possible", () => {
    const d = held(); d.people[1] = { ...d.people[1], hours: 1, training: ["PLC"] };
    // Now 1.5 h a day: 4 days, 1 late; first visit 4.5 h still only room A = 14000.
    expect(makePlan(d).total).toBe(14000);
    // Certified: 2 h a day, 3 days, on time.
    expect(certificateValues(d)[0]).toMatchObject({ person: "Tom", lane: "PLC", saves: 14000 });
  });

  it("prices a missing compare by the best it could show", () => {
    // Only B.KW is left: 2 hours, on time.
    expect(compareValues(held())).toEqual([{ gate: "G1", change: "C1", saves: 18000 }]);
    expect(compareValues({ ...held(), changes: [{ ...gatewayReload, touched: [] }] })).toEqual([]);
  });
});

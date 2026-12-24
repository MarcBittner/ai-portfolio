import { describe, expect, it } from "vitest";
import { lead, person, plan, work, writer } from "./fixtures";
import { frozenOn, simulate } from "./simulate";
import type { Plan } from "./types";

// Day numbers, no holidays: Mon 11 Jan = 0, Fri 15 = 4, Mon 18 = 5, Thu 21 = 8, Thu 28 = 13, Mon 8 Feb = 20.
const fate = (p: Plan, id = "A") => simulate(p).fates.get(id)!;
const dated = (p: Plan, id = "A") => {
  const run = simulate(p);
  const f = run.fates.get(id)!;
  return [f.merged, f.arrives].map((d) => (d === null ? null : run.days[d]));
};

describe("from code to customer", () => {
  it("writes, then gets a second person's approval, then is live in the cloud the same day", () => {
    const f = fate(plan([writer(), lead()], [work("A", { days: 3, review: 1 })]));
    expect(f.steps).toEqual(["write", "write", "write", "review"]);
    expect([f.merged, f.arrives, f.missed]).toEqual([3, 3, false]);
  });

  it("makes the release only when it has soaked: merged on 21 Jan ships 28 Jan, one day later ships 25 Feb", () => {
    const at = (days: number) => dated(plan([writer(), lead()], [work("A", { days, delivery: "self-hosted" })]));
    expect(at(8)).toEqual(["2027-01-21", "2027-01-28"]);
    expect(at(9)).toEqual(["2027-01-22", "2027-02-25"]);
  });

  it("adds the customer's import days for an air-gapped site and works the last merge day back from the date", () => {
    const item = work("A", { days: 8, delivery: "air-gapped", importDays: 8, due: "2027-02-10", fixed: true });
    const p = plan([writer(), lead()], [item]);
    expect(dated(p)).toEqual(["2027-01-21", "2027-02-09"]);
    expect(fate(p).lastMerge).toBe(8);
    const slow = fate(plan([writer(), lead()], [{ ...item, days: 9 }]));
    // 25 Feb plus 8 working days is 9 Mar. The date was 10 Feb (day 22), so 19 working days late.
    expect([slow.missed, slow.late]).toEqual([true, 19]);
  });

  it("says when no release is left before the date", () => {
    const f = fate(plan([writer(), lead()], [work("A", { delivery: "self-hosted", due: "2027-01-27" })]));
    expect([f.lastMerge, f.missed]).toEqual([-1, true]);
  });

  it("skips holidays", () => {
    const p = plan([writer(), lead()], [work("A", { days: 5 })], { holidays: ["2027-01-18"] });
    expect(dated(p)[0]).toBe("2027-01-19");
  });
});

describe("the second person", () => {
  it("waits while the only approver is on call", () => {
    const f = fate(plan([writer(), lead({ onCall: ["2027-01-11"] })], [work("A")]));
    expect(f.steps).toEqual(["write", "wait-approver", "wait-approver", "wait-approver", "wait-approver", "review"]);
  });

  it("never lets the author approve", () => {
    const f = fate(plan([lead()], [work("A", { owner: "lead" })]));
    expect([f.merged, f.arrives, f.missed]).toEqual([null, null, true]);
  });

  it("takes the approver's own writing time, and one approval at a time", () => {
    const p = plan([writer(), person("other"), lead()], [
      work("A", { review: 2 }), work("B", { owner: "other", review: 2 }), work("C", { owner: "lead", days: 2, review: 0 }),
    ]);
    const run = simulate(p);
    // lead: writes C on Mon, approves A Tue-Wed, B Thu-Fri, finishes C on Mon 18.
    expect(["A", "B", "C"].map((id) => run.fates.get(id)!.merged)).toEqual([2, 4, 5]);
    expect(run.fates.get("C")!.steps).toEqual(["write", "wait-owner", "wait-owner", "wait-owner", "wait-owner", "write"]);
  });

  it("starts with approval when the code is already written", () => {
    expect(fate(plan([writer(), lead()], [work("A", { days: 0, review: 1 })])).merged).toBe(0);
  });

  it("lets a coached person approve once both have given the days", () => {
    const p = plan([writer(), person("senior"), lead({ onCall: ["2027-01-18"] })], [work("A", { days: 5 })]);
    expect(fate(p).merged).toBe(10);
    // Coaching takes Mon and Tue. Lead is on call from Mon 18, so the senior approves that day.
    expect(fate({ ...p, coaching: [{ person: "senior", mentor: "lead", area: "pki" }] }).merged).toBe(5);
  });
});

describe("order", () => {
  it("does one thing at a time, first row first, and waits for work it depends on", () => {
    const run = simulate(plan([writer(), person("other"), lead()], [
      work("A", { days: 2 }), work("B", { days: 2 }), work("C", { owner: "other", after: "A" }),
    ]));
    expect(run.fates.get("A")!.merged).toBe(2);
    expect(run.fates.get("B")!.steps).toEqual(["wait-owner", "wait-owner", "write", "write", "review"]);
    expect(run.fates.get("C")!.steps).toEqual(["wait-work", "wait-work", "wait-work", "write", "wait-approver", "review"]);
  });
});

describe("error budget", () => {
  // 99.99% of 28 days leaves 4.032 minutes.
  const spent = { outages: [{ service: "reads", date: "2027-01-11", minutes: 6 }] };
  it("closes merges to a service until the outage is 28 days old", () => {
    const p = plan([writer(), lead()], [work("A", { service: "reads" })], spent);
    expect(dated(p)[0]).toBe("2027-02-08");
    expect(fate(p).steps.slice(0, 3)).toEqual(["write", "review", "frozen"]);
  });

  it("lets security and reliability work through", () => {
    for (const kind of ["security", "reliability"] as const) {
      expect(fate(plan([writer(), lead()], [work("A", { service: "reads", kind })], spent)).merged).toBe(1);
    }
  });

  it("adds outages up inside the window only", () => {
    const outages = [{ service: "reads", date: "2026-12-29", minutes: 3 }, { service: "reads", date: "2027-01-11", minutes: 2 }];
    const r = plan([], [], { outages }).rules;
    expect(frozenOn(r, "reads", "2027-01-25")).toBe(true);
    expect(frozenOn(r, "reads", "2027-01-26")).toBe(false);
    expect(frozenOn({ ...r, outages: [outages[0]] }, "reads", "2027-01-11")).toBe(false);
  });
});

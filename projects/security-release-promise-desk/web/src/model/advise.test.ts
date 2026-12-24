import { describe, expect, it } from "vitest";
import { advise, candidates, hopeless, neededFor, scoreOf, tryFor, type Allowed } from "./advise";
import { applyAll, applyChange } from "./changes";
import { lead, person, plan, work, writer } from "./fixtures";
import { simulate } from "./simulate";

const all: Allowed = { lend: true, swap: true, stop: true, coach: true };
const onCallLead = () => plan(
  [writer(), person("second", { onCall: ["2027-01-18"] }), lead({ onCall: ["2027-01-11"] })],
  [work("A", { due: "2027-01-13" })],
);

describe("the smallest change", () => {
  it("swaps the on-call week when the only approver is on call", () => {
    const best = advise(onCallLead(), all).options[0];
    expect(best.changes).toEqual([{ type: "swap", a: "second", weekA: "2027-01-18", b: "lead", weekB: "2027-01-11" }]);
    expect(best.score.missed).toBe(0);
  });

  it("finds nothing when swaps are ruled out, because the lead cannot coach while on call", () => {
    expect(advise(onCallLead(), { ...all, swap: false }).options).toEqual([]);
  });

  it("coaches a second approver when the approver is away later on", () => {
    // Code is done Fri 15. The lead is away all next week. Coaching on Mon and Tue pushes writing nowhere: the coached
    // person is not the writer. They approve on Mon 18.
    const p = plan([writer(), person("second"), lead({ away: [{ from: "2027-01-18", to: "2027-01-22" }] })],
      [work("A", { days: 5, due: "2027-01-19" })]);
    expect(advise(p, all).options[0].changes).toEqual([{ type: "coach", person: "second", mentor: "lead", area: "pki" }]);
  });

  it("needs two changes when one is not enough", () => {
    // Writer has 3 days of unpromised work first and the lead is on call: order and on-call week both have to change.
    const p = onCallLead();
    const two = { ...p, work: [work("B", { days: 3, due: "", customer: "" }), ...p.work] };
    const r = advise(two, { ...all, lend: false });
    expect(r.options[0].changes).toHaveLength(2);
    expect(r.options[0].changes.map((c) => c.type).sort()).toEqual(["first", "swap"]);
    expect(r.options[0].score.missed).toBe(0);
  });

  it("saves the date that cannot move before one that can", () => {
    const p = plan([writer(), lead()], [work("A", { days: 3, due: "2027-01-14" }), work("B", { days: 3, due: "2027-01-14", fixed: true })]);
    const best = advise(p, all).options[0];
    expect(best.score.fixedMissed).toBe(0);
    expect(best.score.missed).toBe(1);
    expect(best.run.fates.get("B")!.missed).toBe(false);
  });

  it("offers nothing against a freeze", () => {
    const p = plan([writer(), lead()], [work("A", { service: "reads", due: "2027-01-20" })],
      { outages: [{ service: "reads", date: "2027-01-11", minutes: 6 }] });
    expect(advise(p, { ...all, stop: false }).options).toEqual([]);
  });
});

describe("the floor for security and reliability", () => {
  const p = (floor: number) => plan([writer(), person("second"), lead()], [
    work("R", { kind: "reliability", days: 1, review: 1, due: "" }),
    work("F", { owner: "second", days: 5, review: 1, due: "" }),
    work("G", { owner: "second", days: 1, review: 1, due: "" }),
  ], { floor });
  // 2 of 10 days go to reliability. Without F it is 2 of 4.
  it("changes the advice when it is raised", () => {
    expect(scoreOf(p(20)).share).toBe(20);
    expect(advise(p(20), all).options).toEqual([]);
    expect(advise(p(40), all).options[0].changes).toEqual([{ type: "stop", id: "F" }]);
  });
  it("stops unpromised work before it breaks a promise, even when that takes more changes", () => {
    const q = plan([writer(), person("second"), person("third"), lead()], [
      work("R", { kind: "reliability", due: "" }), work("P", { owner: "third", days: 8, due: "2027-02-10" }),
      work("F", { owner: "second", days: 4, due: "" }), work("G", { owner: "second", days: 3, due: "" }),
    ], { floor: 18 });
    // 2/20 = 10%. Without F and G it is 2/11 = 18.2%. Without P it is 2/11 as well.
    expect(advise(q, all).options[0].changes.map((c) => c.type === "stop" && c.id).sort()).toEqual(["F", "G"]);
  });
  it("never offers to stop security work or a date that cannot move", () => {
    const q = plan([writer(), lead()], [work("S", { kind: "security" }), work("X", { fixed: true }), work("Y"), work("Z", { after: "Y" })]);
    expect(candidates(q, all).filter((c) => c.type === "stop")).toEqual([{ type: "stop", id: "Z" }]);
  });
});

describe("changes", () => {
  it("costs handover days to give work away, and only to someone who writes that area", () => {
    const p = plan([writer(), person("second"), person("ui", { writes: ["console"] }), lead()], [work("A", { days: 3 })]);
    expect(applyChange(p, { type: "owner", id: "A", to: "second" })!.work[0]).toMatchObject({ owner: "second", days: 4 });
    expect(applyChange(p, { type: "owner", id: "A", to: "ui" })).toBeNull();
  });

  it("does not put somebody on call who is away or already has that week", () => {
    const p = plan([person("a", { onCall: ["2027-01-11"] }), person("b", { onCall: ["2027-01-18"], away: [{ from: "2027-01-12", to: "2027-01-12" }] })], []);
    expect(applyChange(p, { type: "swap", a: "a", weekA: "2027-01-11", b: "b", weekB: "2027-01-18" })).toBeNull();
  });

  it("counts a stopped promise as a broken one", () => {
    const p = applyChange(plan([writer(), lead()], [work("A")]), { type: "stop", id: "A" })!;
    expect(scoreOf(p).missed).toBe(1);
  });

  it("leaves the plan it was given alone", () => {
    const p = onCallLead();
    const before = JSON.stringify(p);
    applyAll(p, [{ type: "outage", service: "reads", date: "2027-01-11", minutes: 6 }, { type: "out", person: "writer", from: "2027-01-12", to: "2027-01-13" }]);
    advise(p, all);
    expect(JSON.stringify(p)).toBe(before);
  });

  it("agreeing a new date makes the promise kept, but never a date that cannot move", () => {
    const p = plan([writer(), lead()], [work("A", { days: 5, due: "2027-01-12" })]);
    expect(simulate(applyChange(p, { type: "redate", id: "A", due: "2027-01-18" })!).fates.get("A")!.missed).toBe(false);
    expect(applyChange({ ...p, work: [work("A", { fixed: true })] }, { type: "redate", id: "A", due: "2027-02-18" })).toBeNull();
  });
});

it("does not count handover days towards the floor", () => {
  const p = plan([writer(), person("second"), lead()], [work("R", { kind: "reliability", days: 1 }), work("F", { days: 1 })]);
  expect(scoreOf(applyChange(p, { type: "owner", id: "R", to: "second" })!).share).toBe(50);
});

describe("what a change is for", () => {
  it("names the promise that is missed without it", () => {
    const p = onCallLead();
    expect(neededFor(p, advise(p, all).options[0].changes)).toEqual([{ missed: ["A"], belowFloor: false }]);
  });
  it("tells a hopeless date from one that people can still save", () => {
    expect(hopeless(onCallLead(), "A")).toBe(false);
    expect(hopeless(plan([writer(), lead()], [work("A", { days: 5, due: "2027-01-14" })]), "A")).toBe(true);
  });
});

describe("the obvious fixes for one promise", () => {
  it("shows that moving it first or giving it away does not help when the approver is the queue", () => {
    const p = onCallLead();
    const tries = tryFor(p, "A", all);
    const by = (type: string) => tries.find((t) => t.change.type === type)!;
    expect(by("owner").helps).toBe(false);
    expect(by("swap").helps).toBe(true);
  });
});

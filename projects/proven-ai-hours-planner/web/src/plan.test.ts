import { describe, expect, it } from "vitest";
import { actionsFor, makePlan, overrideCost, waitingGain } from "./plan";
import type { Finding, PlanSettings } from "./types";

const S: PlanSettings = { hours: 8, keepComparison: true, comeBack: 50, sessionHours: 4, clinicHours: 3, overrides: {} };

const finding = (over: Partial<Finding>): Finding => ({
  task: "A", team: "T", claims: [], start: 3, connector: "none", claimed: 50, verdict: "proven", reason: "",
  holds: 20, low: 15, high: 25, perItem: 6, perItemLow: 3, perItemHigh: 9, goodItems: 200, bridge: [],
  regular: 9, lapsed: 0, notStarted: 25, leftOut: 0, itemsLapsed: 0, itemsNotStarted: 40, users: null, others: null,
  trend: [], ...over,
});

describe("what an action brings", () => {
  it("counts spreading at the low end of the range and at the share who stayed", () => {
    // 25 not started, 5 kept aside: 20 people x 40 items x 3 min x 9/(9+3) = 1800 min = 30 h, in two sessions of 15 h
    const [a] = actionsFor(finding({ lapsed: 3 }), S).filter((x) => x.kind === "spread");
    expect(a.people).toBe(20);
    expect(a.gains).toEqual([15, 30]);
  });

  it("trains everybody when no comparison group is kept", () => {
    const [a] = actionsFor(finding({}), { ...S, keepComparison: false });
    expect(a.people).toBe(25);
    expect(a.sessions).toBe(3);
  });

  it("wins back at the assumed share", () => {
    // 6 people x 40 items x 3 min x 50% = 360 min = 6 h
    const [a] = actionsFor(finding({ notStarted: 5, lapsed: 6, itemsLapsed: 40 }), S);
    expect([a.kind, a.gains]).toEqual(["winback", [6]]);
  });

  it("counts stopping at the cautious end of the hours lost now", () => {
    const [a] = actionsFor(finding({ verdict: "costs", holds: -14, low: -19, high: -9 }), S);
    expect([a.kind, a.gains]).toEqual(["stop", [9]]);
  });

  it("has no number for work without proof", () => {
    expect(actionsFor(finding({ verdict: "unproven", holds: 0 }), S)[0].gains).toBeNull();
    expect(actionsFor(finding({ verdict: "unjudged", holds: 0 }), S)[0].kind).toBe("measure");
  });
});

describe("the plan", () => {
  // A: 10 people a session, 20 h each. B: one clinic of 3 h for 18 h. C: one session for 21 h.
  const a = finding({ task: "A", notStarted: 25 });
  const b = finding({ task: "B", notStarted: 5, lapsed: 10, itemsLapsed: 72 });
  const c = finding({ task: "C", notStarted: 12, itemsNotStarted: 60 });

  it("finds the best total, not the best first pick", () => {
    // Best return per hour is B (6 h an hour), but B with C is 7 h for 39 h; one session each for C and A is 8 h for 41 h.
    const p = makePlan([a, b, c], S);
    expect(p.picked.map((x) => [x.action.task, x.sessions])).toEqual([["C", 1], ["A", 1]]);
    expect([p.used, p.gain]).toEqual([8, 41]);
    expect(p.left[0].why).toContain("hours");
  });

  it("changes with the hours there are", () => {
    expect(makePlan([a, b, c], { ...S, hours: 11 }).gain).toBe(59);
    expect(makePlan([a, b, c], { ...S, hours: 0 }).picked).toEqual([]);
  });

  it("never trains people on a tool whose connector is still in review, not even on request", () => {
    const open = { ...c, connector: "open" as const };
    const p = makePlan([a, open], { ...S, overrides: { "C|spread": "must" } });
    expect(p.picked.some((x) => x.action.task === "C")).toBe(false);
    expect(p.left.find((x) => x.action.task === "C")!.why).toContain("review");
    // With C approved the best 8 h give 41, without it 40.
    expect(waitingGain([a, open], S, "C")).toBe(1);
  });

  it("obeys a must and says what it costs", () => {
    const u = finding({ task: "U", verdict: "unproven", holds: 0 });
    const s = { ...S, overrides: { "U|rework": "must" as const } };
    const p = makePlan([a, b, c, u], s);
    expect(p.picked.map((x) => x.action.task).sort()).toEqual(["C", "U"]);
    expect(overrideCost([a, b, c, u], s)).toBe(20);
  });

  it("does not say other work brings more when the reader's own choice took the hours", () => {
    const u = finding({ task: "U", verdict: "unproven", holds: 0 });
    const forced = makePlan([a, u], { ...S, hours: 4, overrides: { "U|rework": "must" } });
    expect(forced.left[0].why).toContain("Your own choices");
    expect(makePlan([a], { ...S, hours: 0 }).left[0].why).toContain("more hours than you have");
    expect(makePlan([a, b, c], S).left[0].why).toContain("Other work brings more");
  });

  it("reports musts that do not fit", () => {
    const u = finding({ task: "U", verdict: "unproven", holds: 0 });
    const p = makePlan([a, u], { ...S, hours: 3, overrides: { "U|rework": "must" } });
    expect(p.overspend).toBe(1);
    expect(p.picked.map((x) => x.action.task)).toEqual(["U"]);
  });

  it("reaches a whole team when it stops something", () => {
    const p = makePlan([finding({ verdict: "costs", holds: -14, low: -19, high: -9, regular: 13 })], S);
    expect(p.picked[0].people).toBe(13);
  });

  it("obeys leave out", () => {
    const p = makePlan([a, b, c], { ...S, overrides: { "C|spread": "skip" } });
    expect(p.gain).toBe(40);
    expect(p.left.some((x) => x.action.task === "C" && x.why.includes("You"))).toBe(true);
  });
});

import { describe, expect, it } from "vitest";
import { type Firm, NEVER, type Plan, type Step, bestOrder, leastHours, mondayOf, reasonFor, remedies, run, stepHours, weekDate } from "./engine";
import { sample } from "./sample";

const step = (id: string, skill: number, base: number, needs: string[] = [], over: Partial<Step> = {}): Step =>
  ({ id, name: id, short: id, skill, base, perStaff: 0, floor: true, inFreeze: false, needs, ...over });
const firm = (id: string, over: Partial<Firm> = {}): Firm =>
  ({ id, name: id, staff: 10, files: 100, closes: "2026-12-01", freezeFrom: "2027-02-01", freezeTo: "2027-04-15", connectBy: "", done: [], failsFirst: [], ...over });
const plan = (steps: Step[], firms: Firm[], hours = [40, 40, 40]): Plan => ({ start: "2027-01-04", hours, extra: [0, 0, 0], extraWeeks: 0, steps, firms });
const weekOf = (p: Plan, order: string[], id: string) => run(p, order).firms.find((f) => f.id === id)!;

describe("the calendar", () => {
  it("starts on the Monday of the planning date", () => {
    expect(mondayOf("2027-01-07")).toBe("2027-01-04");
    expect(mondayOf("2027-01-10")).toBe("2027-01-04");
    expect(weekDate("2027-01-04", 4)).toBe("2027-02-01");
  });
  it("rounds hours to the half hour", () => expect(stepHours(step("a", 0, 8, [], { perStaff: 0.25 }), 85)).toBe(29.5));
});

describe("the schedule", () => {
  const chain = [step("a", 0, 10), step("b", 0, 10, ["a"]), step("c", 0, 10, ["b"])];
  it("starts a step only in the week after the steps it needs", () => {
    const r = weekOf(plan(chain, [firm("x")]), ["x"], "x");
    expect(r.runs.map((s) => [s.step, s.first, s.last])).toEqual([["a", 0, 0], ["b", 1, 1], ["c", 2, 2]]);
    expect(r.slack).toBe(1);
  });
  it("gives hours to the first firm first and carries the rest over", () => {
    // 40 a week, 30 each: x takes 30, y gets 10 now and 20 next week.
    const out = run(plan([step("a", 0, 30)], [firm("x"), firm("y")]), ["x", "y"]);
    expect(out.firms[1].runs[0].weeks).toEqual({ 0: 10, 1: 20 });
    expect(out.usedByWeek.map((w) => w[0])).toEqual([40, 20]);
  });
  it("stops work for the whole busy season and picks it up in the first free week", () => {
    // 1 February is week 4. Thursday 15 April is in week 14, so week 15 (19 April) is the first free one.
    const r = weekOf(plan([step("a", 0, 200)], [firm("x")]), ["x"], "x");
    expect(r.runs[0].weeks).toEqual({ 0: 40, 1: 40, 2: 40, 3: 40, 15: 40 });
    expect(r.below).toBe(true);
  });
  it("counts a week as frozen when only its Friday is", () => {
    const r = weekOf(plan(chain, [firm("x", { freezeFrom: "2027-01-22" })]), ["x"], "x");
    expect(r.seasonWeek).toBe(2);
    expect(r.below).toBe(true);
    expect(weekOf(plan(chain, [firm("x", { freezeFrom: "2027-01-23" })]), ["x"], "x").below).toBe(false);
  });
  it("lets a step that touches nobody go on in the season", () => {
    const r = weekOf(plan([step("a", 0, 200, [], { inFreeze: true })], [firm("x")]), ["x"], "x");
    expect(r.floorWeek).toBe(4);
    expect(r.below).toBe(true);
  });
  it("does not touch a firm before it closes, and counts it from that day", () => {
    const r = weekOf(plan([step("a", 0, 10)], [firm("x", { closes: "2027-02-15" })]), ["x"], "x");
    expect(r.seasonWeek).toBe(6);
    expect(r.floorWeek).toBe(15);
  });
  it("does the work twice when the first try fails, the second try a week later", () => {
    const r = weekOf(plan(chain, [firm("x", { failsFirst: ["b"] })]), ["x"], "x");
    expect(r.runs[1]).toMatchObject({ first: 1, failed: 1, last: 2, weeks: { 1: 10, 2: 10 } });
    expect(r.floorWeek).toBe(3);
    expect(r.slack).toBe(0);
  });
  it("ends when a skill has no hours at all", () => expect(weekOf(plan([step("a", 0, 5)], [firm("x")], [0, 0, 0]), ["x"], "x").floorWeek).toBe(NEVER));
  it("ignores a season that is over", () => {
    expect(weekOf(plan([step("a", 0, 200)], [firm("x", { freezeFrom: "2026-09-01", freezeTo: "2026-10-15" })]), ["x"], "x").below).toBe(false);
  });
});

describe("the order", () => {
  // 40 hours in the one week before the season. big needs 40; small and mid need 20 each.
  const p = plan([step("a", 0, 0, [], { perStaff: 1 })], [
    firm("small", { staff: 20, files: 100, freezeFrom: "2027-01-11" }),
    firm("mid", { staff: 20, files: 250, freezeFrom: "2027-01-11" }),
    firm("big", { staff: 40, files: 300, freezeFrom: "2027-01-11" }),
  ]);
  it("protects the most files, not the biggest firm", () => {
    const best = bestOrder(p, ["big", "small", "mid"]);
    expect(run(p, ["big", "small", "mid"]).belowFiles).toBe(350);
    expect(run(p, best.order).belowFirms).toEqual(["big"]);
    expect(best).toMatchObject({ tried: 6, all: true });
  });
  it("says which skill ran out, or that no hours would help", () => {
    expect(reasonFor(p, ["small", "mid", "big"], "big")).toEqual({ kind: "skill", skills: [0], alone: false });
    const long = plan([step("a", 0, 1), step("b", 0, 1, ["a"])], [firm("x", { freezeFrom: "2027-01-11" })]);
    expect(reasonFor(long, ["x"], "x")).toEqual({ kind: "sequence", needWeeks: 2, haveWeeks: 1, closesInSeason: false });
  });
  it("finds the least extra hours", () => {
    // All three need 80 hours in one week: 40 more, which is 5 blocks of 8.
    expect(leastHours(p, ["small", "mid", "big"], 0)).toMatchObject({ extra: [40, 0, 0], weeks: 1, total: 40 });
    // Without mid 60 are needed: 20 more, rounded up to 24. 250 files may stay open.
    expect(leastHours(p, ["small", "mid", "big"], 250)).toMatchObject({ extra: [24, 0, 0] });
    // With big and mid 60 are needed as well, and only 100 files stay open.
    expect(leastHours(p, ["small", "mid", "big"], 100)).toMatchObject({ extra: [24, 0, 0] });
  });
  it("searches a long list by moving firms, and says it did not try all", () => {
    const many = plan(p.steps, Array.from({ length: 10 }, (_, i) => firm(`f${i}`, { staff: 10, files: i, freezeFrom: "2027-01-11" })));
    const best = bestOrder(many, many.firms.map((f) => f.id));
    expect(best.all).toBe(false);
    expect(run(many, best.order).belowFiles).toBe(0 + 1 + 2 + 3 + 4 + 5);
  });
});

describe("the sample", () => {
  const p = sample(), now = p.firms.map((f) => f.id);
  const best = bestOrder(p, now);
  const names = (ids: string[]) => ids.map((id) => p.firms.find((f) => f.id === id)!.name);
  it("leaves four firms open in closing order and one in the best order", () => {
    expect(run(p, now).belowFiles).toBe(28_400);
    const out = run(p, best.order);
    expect(names(out.belowFirms)).toEqual(["Quarrystone Tax Group"]);
    expect(out.latePromises).toHaveLength(2);
    expect(best.tried).toBe(720);
  });
  it("has no hours that help a firm which closes inside its season, but a closing condition does", () => {
    expect(reasonFor(p, best.order, "f6")).toMatchObject({ kind: "sequence", haveWeeks: 0, closesInSeason: true });
    const ways = remedies(p, best.order);
    expect(ways.map((w) => w.kind)).toEqual(["closing"]);
    expect(ways[0].outcome.belowFiles).toBe(0);
  });
  it("gives up the small firm when the rollout at the large one fails, and prices the way back", () => {
    const failed = { ...p, firms: p.firms.map((f) => (f.id === "f4" ? { ...f, failsFirst: ["mfa"] } : f)) };
    expect(run(failed, best.order).belowFiles).toBe(22_900);
    const again = bestOrder(failed, best.order);
    expect(names(run(failed, again.order).belowFirms).sort()).toEqual(["Marrow Creek Bookkeeping", "Quarrystone Tax Group"]);
    expect(run(failed, again.order).belowFiles).toBe(10_400);
    const hours = remedies(failed, again.order).find((w) => w.kind === "hours")!;
    expect(hours.outcome.belowFirms).toEqual(["f6"]);
    expect(run(hours.plan, hours.order).belowFiles).toBe(8300);
  });
});

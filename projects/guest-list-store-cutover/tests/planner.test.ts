import { describe, expect, test } from "vitest";
import { ALL_MASKS, DEFAULT_SETTINGS } from "../src/shared/fixes.ts";
import { advise, bestPlan } from "../src/shared/planner.ts";
import { blockers, brokenBy } from "../src/shared/rules.ts";
import type { Engineer, Evidence, Settings, WeddingEvidence } from "../src/shared/types.ts";

const MONDAY = "2027-05-03";
const COMPARE = 1, MARKER = 2, LEDGER = 4, COUNT = 8, TRIGGER = 16;

/** A wedding whose stores agree exactly when `clean(mask)` holds. */
function wedding(id: string, date: string, clean: (mask: number) => boolean, extra: Partial<WeddingEvidence> = {}): WeddingEvidence {
  return {
    id, couple: id, date, partyCount: 1, headcount: 10, phones: [], store: "firebase",
    byMask: Array.from({ length: ALL_MASKS }, (_, m) => (clean(m) ? 0 : 1)),
    outcomes: [{ headcount: 10, differences: [] }, { headcount: 11, differences: [] }], tape: [], split: [], ...extra,
  };
}
const has = (...bits: number[]) => (mask: number) => bits.every((b) => mask & b);
const always = () => true;
const week = (...weddings: WeddingEvidence[]): Evidence => ({ asOf: MONDAY, shipped: 0, weddings });
const person = (name: string, freeDays: number, knows: Engineer["knows"], busyOn: Engineer["busyOn"] = null): Engineer =>
  ({ name, freeDays, knows, busyOn });
const settings: Settings = DEFAULT_SETTINGS;

describe("may this wedding move today", () => {
  test("the freeze starts 14 days before the wedding: 17 May is allowed, 16 May is not", () => {
    expect(blockers(wedding("a", "2027-05-17", always), MONDAY, 0, settings)).toEqual([]);
    expect(blockers(wedding("a", "2027-05-16", always), MONDAY, 0, settings)).toEqual(["frozen"]);
    expect(blockers(wedding("a", MONDAY, always), MONDAY, 0, settings)).toEqual(["frozen"]);
    expect(blockers(wedding("a", "2027-05-02", always), MONDAY, 0, settings)).toEqual([]);
  });

  test("an old phone seen 30 days ago blocks, 31 days ago does not, and the trigger lifts it", () => {
    const seen = (lastSeen: string, app = "5.8") => wedding("a", "2027-08-01", always, { phones: [{ owner: "x", app, lastSeen }] });
    expect(blockers(seen("2027-04-03"), MONDAY, 0, settings)).toEqual(["old-phone"]);
    expect(blockers(seen("2027-04-02"), MONDAY, 0, settings)).toEqual([]);
    expect(blockers(seen("2027-05-02"), MONDAY, TRIGGER, settings)).toEqual([]);
    expect(blockers(seen("2027-05-02", "6.0"), MONDAY, 0, settings)).toEqual([]);
    expect(blockers(seen("2027-05-02", "10.1"), MONDAY, 0, settings)).toEqual([]);
  });

  test("a fix that breaks a matching wedding is found, a moved wedding is left out", () => {
    const fragile = (mask: number) => !(mask & COMPARE) || !!(mask & COUNT);
    const a = wedding("a", "2027-08-01", fragile), b = wedding("b", "2027-08-01", fragile, { store: "postgres" });
    expect(brokenBy([a, b], 0, COMPARE).map((w) => w.id)).toEqual(["a"]);
    expect(brokenBy([a, b], 0, COMPARE | COUNT)).toEqual([]);
  });
});

describe("the week's plan", () => {
  test("a fix of one day is live on Tuesday, when a wedding on 18 May still has 14 days and one on 17 May has 13", () => {
    const plan = bestPlan(week(wedding("in", "2027-05-18", has(COUNT)), wedding("out", "2027-05-17", has(COUNT))),
      [person("M", 1, ["Guest API"])], settings);
    expect(plan.moves).toEqual({ in: 1 });
    expect(plan.steps).toMatchObject([{ fix: "count", owner: "M", start: 0, finish: 1, liveOn: 1 }]);
  });

  test("the more urgent fix goes first when one person does both", () => {
    // Count first: live Tue, marker live Thu, when "soon" has 13 days left. Marker first: live Wed with 14.
    const plan = bestPlan(week(wedding("soon", "2027-05-19", has(MARKER)), wedding("far", "2027-08-01", has(COUNT))),
      [person("M", 3, ["Guest API", "Sync worker"])], settings);
    expect(plan.steps.map((s) => s.fix)).toEqual(["marker", "count"]);
    expect(plan.moves).toEqual({ soon: 2, far: 3 });
  });

  test("a finished fix waits for the one it needs when it would break a matching wedding", () => {
    const frozen = wedding("frozen", "2027-05-12", (m) => !(m & COMPARE) || !!(m & COUNT));
    const plan = bestPlan(week(frozen, wedding("late", "2027-08-01", has(COMPARE, COUNT))),
      [person("S", 1, ["Sync worker"]), person("G", 2, ["Guest API"])], { ...settings, fixDays: { ...settings.fixDays, count: 2 } });
    expect(plan.steps.map((s) => [s.fix, s.finish, s.liveOn])).toEqual([["compare", 1, 2], ["count", 2, 2]]);
    expect(plan.moves).toEqual({ late: 2 });
  });

  test("no plan when nobody has the days, and the advice says what one more person is worth", () => {
    const advice = advise(week(wedding("a", "2027-08-01", has(TRIGGER)), wedding("b", "2027-08-01", has(TRIGGER))),
      [person("D", 2, ["Firebase"])], settings);
    expect(advice.plan.steps).toEqual([]);
    expect(advice.fixes.find((f) => f.fix.id === "trigger")).toMatchObject({ verdict: "short", weddings: 2 });
    expect(advice.soleExperts).toContainEqual({ area: "Firebase", name: "D" });
  });

  test("work nobody needs is stopped, and staying on it has a price", () => {
    // Staying: ledger to day 2, compare live Thu with 12 days left. Stopping: live Tue with 14.
    const advice = advise(week(wedding("a", "2027-05-18", has(COMPARE))),
      [person("T", 3, ["Sync worker"], "ledger")], settings);
    expect(advice.fixes.find((f) => f.fix.id === "ledger")).toMatchObject({ verdict: "stop" });
    expect(advice.plan.moves).toEqual({ a: 1 });
    expect(advice.stayCost).toBe(1);
  });

  test("pairing takes the same days from a second person, or the fix does not fit", () => {
    const board = week(wedding("a", "2027-08-01", has(TRIGGER)));
    const team = (days: number) => [person("D", 3, ["Firebase"]), person("F", days, ["Guest API"])];
    const pair = { ...settings, pair: true };
    expect(bestPlan(board, team(3), pair).steps).toMatchObject([{ owner: "D", partner: "F", finish: 3 }]);
    expect(bestPlan(board, team(2), pair).steps).toEqual([]);
    expect(bestPlan(board, team(2), settings).steps).toMatchObject([{ owner: "D", partner: null }]);
  });

  test("an export taken on a Wednesday is planned on working days: Wed, Thu, Fri, Mon, Tue, Wed", () => {
    // Three days of work from Wednesday 5 May end on Friday, so the fix is live on Monday 10 May, day 5.
    const board = { ...week(wedding("a", "2027-08-01", has(TRIGGER))), asOf: "2027-05-05" };
    const plan = bestPlan(board, [person("D", 3, ["Firebase"])], settings);
    expect(plan.steps).toMatchObject([{ liveOn: 5 }]);
    expect(plan.moves).toEqual({ a: 5 });
  });

  test("on a Saturday nothing moves before Monday", () => {
    expect(bestPlan({ ...week(wedding("a", "2027-08-01", always)), asOf: "2027-05-08" }, [], settings).moves).toEqual({ a: 2 });
  });

  test("somebody may finish what they are on without knowing the area, so staying is never better than the best plan", () => {
    const advice = advise(week(wedding("a", "2027-08-01", has(LEDGER))), [person("G", 2, ["Guest API"], "ledger")], settings);
    expect(advice.plan.moves).toEqual({ a: 2 });
    expect(advice.stayCost).toBe(0);
  });

  test("a fix that only decides which wedding moves says so in guests, not in zero weddings", () => {
    // One day of work and two fixes that move one wedding each: the one with more guests wins.
    const big = wedding("big", "2027-08-01", has(COUNT), { headcount: 90 });
    big.outcomes = [{ headcount: 90, differences: [] }, { headcount: 91, differences: [] }];
    const advice = advise(week(wedding("small", "2027-08-01", has(COMPARE)), big), [person("I", 1, ["Sync worker", "Guest API"])], settings);
    expect(advice.fixes.find((f) => f.fix.id === "count")!.reason).toBe("Without it, as many weddings move by next Monday, but with 80 fewer guests.");
    expect(advice.fixes.find((f) => f.fix.id === "compare")!.reason)
      .toBe("Worth 1 wedding, but it needs 1 day of Sync worker work. I has 1 free, and the plan spends it on fixes that are worth more.");
  });

  test("the largest team the screen accepts gets its advice in two seconds", () => {
    const team = Array.from({ length: 8 }, (_, i) => person(`P${i}`, 5 - (i % 3), i % 2 ? ["Sync worker", "Guest API"] : ["Firebase", "Sync worker"]));
    const board = week(...Array.from({ length: 60 }, (_, i) => wedding(`w${i}`, `2027-05-${17 + (i % 14)}`, has(1 << (i % 5)))));
    const start = performance.now();
    expect(advise(board, team, settings).plan.steps).toHaveLength(5);
    expect(performance.now() - start).toBeLessThan(2000);
  });
});

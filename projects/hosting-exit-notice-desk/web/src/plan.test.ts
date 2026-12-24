import { describe, expect, it } from "vitest";
import { addWeeks, applyMove, chance, dateText, money, monthTicks, recordOff, reorder, toDay } from "./plan";
import type { Plan } from "./types";

const client = (name: string, after = "") => ({
  name, after, weeks: 4, started: false, devops: 1, cloud: 0, systems: 0, us_only: false, bake_weeks: 2, aws_monthly: 100,
  freezes: [], freeze_lifted: false, freeze_credit: 0,
});
const plan = {
  aws: { baseline_monthly: 1000 }, extra: [], finished: [], work: [{ name: "Portal", paused: false }],
  environments: [client("A"), client("B", "A"), client("C")],
} as unknown as Plan;

describe("changes to a plan", () => {
  it("applies each kind of move without touching the old plan", () => {
    expect(applyMove(plan, { kind: "pause", target: "Portal" }).work[0].paused).toBe(true);
    expect(applyMove(plan, { kind: "lift", target: "B" }).environments[1].freeze_lifted).toBe(true);
    expect(applyMove(plan, { kind: "hire", target: "us:cloud" }).extra).toEqual([{ site: "us", skill: "cloud" }]);
    expect(plan.work[0].paused).toBe(false);
    expect(plan.extra).toEqual([]);
  });
  it("adds rework and moves clients, stopping at the ends", () => {
    expect(addWeeks(plan, "B", 3).environments[1].weeks).toBe(7);
    expect(reorder(plan, "C", -1).environments.map((e) => e.name)).toEqual(["A", "C", "B"]);
    expect(reorder(plan, "A", -1)).toBe(plan);
  });
  it("turns a finished client into evidence and frees those that waited for it", () => {
    const next = recordOff(plan, "A", 4, 6);
    expect(next.environments.map((e) => [e.name, e.after])).toEqual([["B", ""], ["C", ""]]);
    expect(next.finished).toEqual([{ name: "A", planned: 4, actual: 6 }]);
    expect(next.aws.baseline_monthly).toBe(1100);
  });
});

describe("text on the screen", () => {
  it("writes money, chances and dates", () => {
    expect([17_964_871, 999_600, 883_034, -1_600].map(money)).toEqual(["$17.96M", "$1.00M", "$883k", "-$2k"]);
    expect([0, 0.002, 0.2, 0.998, 1].map(chance)).toEqual(["0 of 100", "under 1 of 100", "20 of 100", "over 99 of 100", "100 of 100"]);
    expect([0.205, 0.21, 0.053].map((n) => chance(n))).toEqual(["21 of 100", "21 of 100", "5 of 100"]);
    expect(chance(0.053, 5)).toBe("5.3 of 100");
    expect(chance(0.2, 5)).toBe("20 of 100");
    expect(money(2_500)).toBe("$3k");
    expect(dateText("2027-07-04")).toBe("4 Jul 2027");
    expect(dateText(null)).toBe("not within 3 years");
  });
  it("puts one tick on the first of each month", () => {
    const ticks = monthTicks(toDay("2027-11-15"), toDay("2028-02-10"));
    expect(ticks.map((t) => t.label)).toEqual(["Dec", "Jan 2028", "Feb"]);
    expect(ticks[0].day).toBe(toDay("2027-12-01"));
    expect(monthTicks(toDay("2027-11-15"), toDay("2029-06-10")).map((t) => t.label))
      .toEqual(["Jan 2028", "Apr", "Jul", "Oct", "Jan 2029", "Apr"]);
  });
});

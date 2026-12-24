import { describe, expect, it } from "vitest";
import type { Design } from "./design";
import { call, design, sample, svc } from "./testing";
import { review } from "./rules";
import { advise, solve } from "./solve";

const moves = (d: Design, frozen: string[] = []) => advise(d, frozen).plan?.changes.map((c) => `${c.service} > ${c.to}: ${c.what.join(", ")}`);

describe("the least work", () => {
  it("changes nothing when nothing is wrong", () => {
    const fixed = solve(sample())!.design;
    expect(solve(fixed)).toMatchObject({ effort: 0, changes: [] });
  });

  it("gives every change a drill that fails without it", () => {
    const plan = solve(sample())!;
    expect(review(plan.design).failed).toBe(0);
    expect(advise(sample(), []).complete).toBe(true);
    expect(plan.changes.every((c) => c.without.startsWith("when "))).toBe(true);
  });
});

describe("a team that cannot move", () => {
  it("moves the work to another team when that is possible", () => {
    const all = advise(sample(), []).plan!, without = advise(sample(), ["AI platform"]).plan!;
    expect(all.teams).toContain("AI platform");
    expect(without.teams).not.toContain("AI platform");
    expect(without.effort).toBeGreaterThan(all.effort);
    expect(moves(sample(), ["AI platform"])!.join()).toContain("commitment-agent > model-gateway");
    expect(review(without.design).failed).toBe(0);
  });
  it("names the drills nobody else can fix", () => {
    const a = advise(sample(), ["Data partners"]);
    expect([a.plan, a.nearest]).toEqual([null, null]);
    expect(a.stuck).toEqual([{ leaf: "county-search", mode: "hang" }]);
  });
});

describe("a design too large to search", () => {
  it("says the search stopped, not that there is no plan", () => {
    const names = [..."abcdef"], fallback = { gives: "f", ms: 50, live: false };
    const d = design([
      ...names.map((n, i) => svc(n, { calls: [call(names[i + 1] ?? "x", 9000, 3, { fallback }), call(i % 2 ? "y" : "z", 2000 + i * 100, 3, { fallback })] })),
      ...["x", "y", "z"].map((n, i) => svc(n, { p99_ms: 300 + i * 170, effect: "order", dedupes: true, capacity_rps: 100 }))], { promise_ms: 20_000 });
    const a = advise(d, []);
    expect([a.plan, a.nearest, a.stuck, a.complete]).toEqual([null, null, [], false]);
  });
});

describe("a promise that cannot be kept", () => {
  const d = () => design([svc("a", { work_ms: 100, calls: [call("x", 1500, 2, { backoff_ms: 100, fallback: { gives: "f", ms: 0, live: true } })] }), svc("x", { p99_ms: 1000 })], { promise_ms: 2000 });
  it("offers the shortest one that can: 100 + 1100 + 100 + 1100", () => {
    const a = advise(d(), []);
    expect(a.plan).toBeNull();
    expect(a.nearest!.design.journey.promise_ms).toBe(2400);
    expect(review(a.nearest!.design).failed).toBe(0);
  });
  it("raises the promise with the team frozen: 100 + 1500 + 100 + 1500", () => {
    expect(advise(d(), ["team a"]).nearest!.design.journey.promise_ms).toBe(3200);
  });
});

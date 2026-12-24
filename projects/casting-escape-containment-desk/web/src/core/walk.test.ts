import { describe, expect, it } from "vitest";
import { logCheck, recordResults, release } from "./actions";
import { analyze, count, heatHold } from "./engine";
import { makePlan } from "./plan";
import { containmentRecord } from "./record";
import { sample, SAMPLE_SETTINGS as S } from "./sample";
import type { Dataset, Settings } from "./types";

const piles = (d: Dataset, s: Settings) => {
  const a = analyze(d, s);
  return [count(a, "free"), count(a, "hold"), count(a, "notify")];
};

/** The numbers the README and the screen promise for the sample. */
describe("the guided path on the sample", () => {
  it("escape, plan, release, failed check, recovery", () => {
    let d = sample();
    let s = S;
    expect(piles(d, s)).toEqual([28, 32, 23]);
    expect(heatHold(analyze(d, s))).toEqual({ heats: ["H-72"], missed: 40, stoppedForNothing: 4 });
    expect(makePlan(d, s, 0).orders).toEqual(["SO-501", "SO-502"]);

    const p = makePlan(d, s, s.hours);
    expect([p.blades.length, p.orders.length, p.lateCost]).toEqual([14, 4, 0]);
    expect(p.oneByOne.orders).toEqual(["SO-501", "SO-502", "SO-503"]);
    d = recordResults(d, s, p.blades, "CT-1", "accept");
    s = { ...s, hours: 1 };
    expect(piles(d, s)).toEqual([60, 0, 15]);

    d = release(d, s, "SO-501");
    d = logCheck(d, "XR-2", "fail");
    expect(piles(d, s)).toEqual([28, 20, 27]);
    expect(analyze(d, s).causes.map((c) => c.cleared)).toEqual([false, false, false]);
    expect(makePlan(d, s, 1).orders).toHaveLength(2);
    const more = makePlan(d, s, 3);
    expect([more.blades.length, more.orders.length]).toEqual([5, 3]);
    d = recordResults(d, s, more.blades, "CT-1", "accept");
    for (const id of more.orders) d = release(d, s, id);
    expect(d.orders.every((o) => o.released)).toBe(true);

    const text = containmentRecord(d, s, analyze(d, s));
    expect(text).toContain("To: Turbine customer A");
    expect(text).toContain("XR-2: found 45 of 46");
    expect(text).toContain("SO-504 (9 x RB-240");
  });

  it("a different lab finding changes the answer: other causes, other stations", () => {
    expect(piles(sample(), { ...S, mode: "Ceramic inclusion" })).toEqual([56, 4, 4]);
    const crack = { ...S, mode: "Heat-treat crack" };
    expect(piles(sample(), crack)).toEqual([48, 12, 3]);
    expect(makePlan(sample(), crack, 8).refused).toContain("52.1%");
  });

  it("a milder bad batch needs more clean blades, so more stays on hold", () => {
    const planned = makePlan(sample(), { ...S, oneIn: 10 }, 8);
    expect(planned.orders).toHaveLength(3);
  });
});

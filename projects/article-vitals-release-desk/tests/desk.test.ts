import { describe, expect, it } from "vitest";
import { impacts, p75, vitals } from "../lib/attribution";
import { scorecard } from "../lib/delivery";
import { PROPOSED, approvable, fixed, review } from "../lib/review";
import { BUDGET, METRICS, NOW_MINUTE, PAGE_TYPES, samples } from "../lib/traffic";

describe("release attribution", () => {
  it("takes the 75th percentile", () => {
    expect(p75([4, 1, 3, 2])).toBe(3);
  });

  it("blames only the ad stack release, not the latest one", () => {
    const found = impacts(samples());
    expect(found.filter((f) => f.cause.length).map((f) => f.release.id)).toEqual(["R2"]);
    expect(found[1].cause).toEqual(["lcp", "cls"]);
  });

  it("shows only article pages over budget before anything is undone", () => {
    const over = PAGE_TYPES.filter((page) => {
      const v = vitals(samples(), [page], 640, NOW_MINUTE);
      return METRICS.some((m) => v[m] > BUDGET[m]);
    });
    expect(over).toEqual(["Article"]);
  });

  it("brings article pages back inside budget only when the right release is undone", () => {
    const after = (id: string) => vitals(samples({ [id]: NOW_MINUTE }, NOW_MINUTE + 60), ["Article"], NOW_MINUTE, NOW_MINUTE + 60);
    expect(after("R2").lcp).toBeLessThan(BUDGET.lcp);
    expect(after("R2").cls).toBeLessThan(BUDGET.cls);
    expect(after("R1").lcp).toBeGreaterThan(BUDGET.lcp);
  });
});

describe("design review", () => {
  it("needs both the fixes and a named human reviewer", () => {
    expect(approvable(PROPOSED)).toBe(false);
    expect(review(fixed(PROPOSED)).filter((c) => !c.pass).map((c) => c.rule)).toEqual(["A named engineer read it"]);
    expect(approvable({ ...fixed(PROPOSED), humanReviewer: "Sam R." })).toBe(true);
  });
});

describe("delivery scorecard", () => {
  it("counts today's failed release against its team", () => {
    const rate = (extra = false) =>
      scorecard(extra ? [{ team: "Revenue platforms", leadHours: 70, failed: true, restoreMinutes: 235 }] : [])[3].failureRate;
    expect(rate(true)).toBeGreaterThan(rate());
  });
});

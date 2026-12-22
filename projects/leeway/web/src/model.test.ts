import { describe, expect, it } from "vitest";
import { counts, headline, nearest, type Row, untested, worth } from "./model";

const row = (verdict: Row["verdict"], covered: number, floor: number, more: Partial<Row> = {}) =>
  ({ type: verdict, verdict, covered, right: covered, floor, later_cases: 100, precision: 1, more_cases: null, approve_all: { precision: 0.96 }, ...more }) as Row;

const noAi = row("no_ai", 95, 0.94);

describe("approving every case is never counted as running alone", () => {
  it("is its own count", () => {
    expect(counts([noAi])).toMatchObject({ run_alone: 0, no_ai: 1 });
  });
  it("is named apart in the money", () => {
    expect(worth([noAi], 12, 90)).toMatchObject({ alone: 95, earned: 0, noAi: 95, cost: 1710 });
  });
  it("says zero in the headline, with the nearest kind", () => {
    const near = row("suggest", 172, 0.942, { label: "Weight-loss drugs", right: 168, precision: 168 / 172 });
    expect(headline([noAi, near], 0.9)).toBe("0 of 2 kinds have earned it. One needs no AI at all. Nearest: weight-loss drugs, 168 of 172 right.");
  });
});

describe("worth", () => {
  it("leaves out the kinds that only suggest", () => {
    const w = worth([row("run_alone", 100, 0.9), row("suggest", 500, 0.8)], 12, 200);
    expect([w.alone, w.earned, w.hours, w.cost]).toEqual([100, 100, 20, 4000]);
    expect(w.errorsBound).toBeCloseTo(10);
  });
  it("is zero when nothing may skip review", () => {
    expect(worth([row("do_not", 0, 0)], 12, 40).cost).toBe(0);
  });
});

describe("closest to earning it", () => {
  it("needs covered later cases and over 90 % right, smallest gap first", () => {
    const far = row("suggest", 17, 0.73, { type: "far", precision: 0.94 });
    const near = row("suggest", 172, 0.94, { type: "near", precision: 0.977 });
    const weak = row("suggest", 100, 0.8, { type: "weak", precision: 0.85 });
    expect(nearest([far, weak, near, row("no_data", 0, 0), noAi], 0.9).map((r) => r.type)).toEqual(["near", "far"]);
  });
  it("lists thin kinds apart and drops anything over 1,000", () => {
    expect(untested([row("no_data", 0, 0, { more_cases: 4173 }), row("no_data", 0, 0, { more_cases: 10 })]).map((r) => r.more_cases)).toEqual([10]);
  });
});

describe("counts", () => {
  it("leaves out rare types", () => {
    expect(counts([row("run_alone", 1, 1), row("no_data", 0, 0, { later_cases: 3 })])).toMatchObject({ run_alone: 1, no_data: 0, shown: 1 });
  });
});

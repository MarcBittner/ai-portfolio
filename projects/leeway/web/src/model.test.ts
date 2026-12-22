import { describe, expect, it } from "vitest";
import { counts, type Row, worth } from "./model";

const row = (verdict: Row["verdict"], covered: number, floor: number, later = 100) => ({ verdict, covered, floor, later_cases: later }) as Row;

describe("worth", () => {
  it("counts only the green types", () => {
    const w = worth([row("run_alone", 100, 0.9), row("suggest", 500, 0.8)], 12, 40);
    expect([w.alone, w.hours, w.cost]).toEqual([100, 20, 4000]);
    expect(w.errorsBound).toBeCloseTo(10);
  });
  it("is zero when nothing is green", () => {
    expect(worth([row("do_not", 0, 0)], 12, 40).cost).toBe(0);
  });
});

describe("counts", () => {
  it("leaves out rare types", () => {
    expect(counts([row("run_alone", 1, 1), row("no_data", 0, 0, 3)])).toMatchObject({ run_alone: 1, no_data: 0, shown: 1 });
  });
});

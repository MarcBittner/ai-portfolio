import { describe, expect, it } from "vitest";
import { flaggedSooner } from "./claims";
import { settings, studies, START } from "./fixtures";

const signed = (hours: number, urgent: boolean, source: string) =>
  ({ urgent, source, acquired: START, sent: START + 1, result: START + 3, opened: START + 4, signed: START + hours * 60 });

describe("are flagged studies reported sooner", () => {
  it("drops the claim when emergency patients explain all of it", () => {
    // Emergency reports take 2 h and GP reports 40 h, flagged or not. Most flags are emergency patients.
    const c = flaggedSooner(studies([60, signed(2, true, "ED")], [40, signed(2, false, "ED")],
      [20, signed(40, true, "GP")], [180, signed(40, false, "GP")]), settings());
    expect(c.rawSaving).toBeCloseTo(0.95); // 2 h against 40 h
    expect(c.saving).toBeCloseTo(0);
    expect(c.holds).toBe(false);
  });

  it("keeps it when flagged studies are sooner within each source", () => {
    const c = flaggedSooner(studies([60, signed(1, true, "ED")], [40, signed(2, false, "ED")],
      [20, signed(20, true, "GP")], [180, signed(40, false, "GP")]), settings());
    // Weighted by flagged studies: unflagged (60 x 2 + 20 x 40) / 80 = 11.5 h, flagged (60 x 1 + 20 x 20) / 80 = 5.75 h.
    expect(c.saving).toBeCloseTo(0.5);
    expect(c.holds).toBe(true);
  });

  it("does not hold when one source goes the other way", () => {
    const c = flaggedSooner(studies([60, signed(3, true, "ED")], [40, signed(2, false, "ED")],
      [20, signed(10, true, "GP")], [180, signed(40, false, "GP")]), settings());
    expect(c.holds).toBe(false);
  });

  it("will not compare fewer than 20 a side", () => {
    const c = flaggedSooner(studies([19, signed(1, true, "GP")], [180, signed(40, false, "GP")]), settings());
    expect(c.groups[0].enough).toBe(false);
    expect(c.holds).toBe(false);
  });
});

it("does not mistake noise for a saving", () => {
  // Same spread of times on both sides, 24 flagged against 400: a gap can appear, but shuffling finds it easily.
  const c = flaggedSooner(studies(...Array.from({ length: 424 }, (_, i): [number, object] =>
    [1, signed(1 + ((i * 37) % 97), i % 53 < 3, "GP")])), settings());
  expect(c.holds).toBe(false);
});

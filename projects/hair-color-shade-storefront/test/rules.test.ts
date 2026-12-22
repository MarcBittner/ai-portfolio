import { describe, expect, it } from "vitest";
import { findShade } from "../src/shared/catalog";
import { runEvals } from "../src/shared/evals";
import { DEFAULT_PROFILE, matchShades } from "../src/shared/match";
import { changeSubscription, price, type Subscription } from "../src/shared/store";

const sub: Subscription = { id: "1", shadeId: "walnut", weeks: 6, status: "active", nextShip: "2030-01-01", history: [] };

describe("shade matching", () => {
  it("never lifts more than two levels and covers heavy gray fully", () => {
    for (let level = 1; level <= 9; level++) {
      for (const m of matchShades({ ...DEFAULT_PROFILE, level, gray: 70, goal: "lighter" })) {
        expect(m.shade.level).toBeGreaterThan(level);
        expect(m.shade.level).toBeLessThanOrEqual(level + 2);
        expect(findShade(m.shade.id)!.gray).toBe("full");
      }
    }
  });
});

describe("guide checks", () => {
  it("passes every fixed case", async () => {
    expect((await runEvals()).filter((r) => !r.pass)).toEqual([]);
  });
});

describe("subscription", () => {
  it("skips one cycle, will not skip while paused and stays cancelled", () => {
    expect(changeSubscription(sub, { action: "skip" }, "2029-12-01").nextShip).toBe("2030-02-12");
    const paused = changeSubscription(sub, { action: "pause" }, "2029-12-01");
    expect(() => changeSubscription(paused, { action: "skip" }, "2029-12-01")).toThrow(/Resume/);
    const cancelled = changeSubscription(sub, { action: "cancel" }, "2029-12-01");
    expect(() => changeSubscription(cancelled, { action: "resume" }, "2029-12-01")).toThrow(/cancelled/);
    expect(price("walnut", 6)).toBe(2720);
  });
});

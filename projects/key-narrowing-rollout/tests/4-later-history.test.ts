import { describe, expect, it } from "vitest";
import { analyseKey, WINDOW } from "../src/evidence.ts";
import { seededHistory, START_MS } from "./pg.ts";
import { sureOf } from "../src/confidence.ts";
import { brokenBy } from "../src/roles.ts";
import expected from "./expected.json" with { type: "json" };

const DAY = 86_400_000;

describe("4. sixty days to propose, thirty to test", () => {
  it("refuses exactly the calls written by hand", async () => {
    const h = await seededHistory();
    expect([WINDOW.start, WINDOW.split, WINDOW.end].map((t) => new Date(t).toISOString().slice(0, 10))).toEqual(["2026-09-16", "2026-11-15", "2026-12-15"]);
    for (const [key, want] of Object.entries(expected.keys)) {
      const a = analyseKey(key, h.usage.filter((u) => u.key === key), h.universe);
      expect([key, a.later.refused]).toEqual([key, want.laterRefused]);
      if ("refusedOn" in want) expect(new Date(a.later.examples[0]!.at).toISOString().slice(0, 10)).toBe(want.refusedOn);
    }
    expect(brokenBy(h.usage).sort()).toEqual(expected.brokenByRoles);
  }, START_MS);

  it("once is never enough, and a rhythm longer than a third of the window is not proven", () => {
    const w = { start: 0, end: 90 * DAY };
    expect(sureOf([5], 1, w).level).toBe("once");
    expect(sureOf([5, 6], 400, w).level).toBe("rare");
    expect(sureOf([15, 46, 76], 3, w).level).toBe("rare");
    expect(sureOf([1, 8, 15, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85], 13, w).level).toBe("sure");
  });
});

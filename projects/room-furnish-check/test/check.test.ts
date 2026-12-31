import { describe, expect, it } from "vitest";
import { ROOMS } from "../web/data";
import { changes, check, inSwing, type Piece } from "../web/check";
import recorded from "../web/recorded.json";

const living = ROOMS[0];
const passing = recorded.runs.find((r) => r.room === "living" && r.tries.length === 3)!.tries[2];
const failed = (p: Piece[], budget?: number) => check(living, p, budget).checks.filter((c) => !c.ok).map((c) => c.id);
const at = (i: number, change: Partial<Piece>) => passing.map((p, k) => (k === i ? { ...p, ...change } : p));
const sofa = passing.findIndex((p) => p.sku.startsWith("sofa"));

describe("check", () => {
  it("passes the recorded third try and fails its first", () => {
    const run = recorded.runs.find((r) => r.room === "living" && r.tries.length === 3)!;
    expect(failed(run.tries[2])).toEqual([]);
    expect(failed(run.tries[0])).toContain("walk");
  });
  it("sees a piece in the door swing, and not one just outside the curve", () => {
    expect(failed(at(sofa, { x: 50, z: living.d - 20, rot: 0 }))).toContain("door");
    expect(inSwing(living, { x0: 8 + 30, x1: 60, z0: living.d - 60, z1: living.d - 30 })).toBe(false);
    expect(inSwing(living, { x0: 8 + 20, x1: 60, z0: living.d - 30, z1: living.d - 20 })).toBe(true);
  });
  it("sees a piece through a wall and two pieces in one place", () => {
    expect(failed(at(sofa, { x: 5 }))).toContain("room");
    expect(failed(at(sofa === 0 ? 1 : 0, { x: passing[sofa].x, z: passing[sofa].z }))).toContain("room");
  });
  it("needs 36 inches: a gap of 34 is not a way through", () => {
    const wall = (gap: number): Piece[] => [
      { sku: "sofa-3-grey", x: 42, z: 80, rot: 0 }, { sku: "sofa-3-grey", x: 84 + gap + 42, z: 80, rot: 0 },
      { sku: "case-low", x: 100, z: 7, rot: 0 },
    ];
    const room = { ...living, w: 204, door: { ...living.door, at: 8 } };
    const way = (gap: number) => check({ ...room, w: 168 + gap }, wall(gap)).checks.find((c) => c.id === "walk")!.ok;
    expect(way(36)).toBe(true);
    expect(way(34)).toBe(false);
  });
  it("marks the dearest piece when the budget drops below the total", () => {
    const r = check(living, passing, 500);
    expect(failed(passing, 500)).toEqual(["budget"]);
    expect(r.flags.filter((f) => f.length)).toHaveLength(1);
    expect(r.flags[sofa][0]).toContain("over budget");
  });
  it("counts what changed between two tries", () => {
    expect(changes(passing, at(sofa, { x: passing[sofa].x + 10 }))).toEqual([expect.stringContaining("moved 10 in")]);
    expect(changes(passing, passing)).toEqual([]);
  });
});

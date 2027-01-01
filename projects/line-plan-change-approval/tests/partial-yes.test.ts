import { describe, expect, it } from "vitest";
import { samplePlan } from "../src/domain/data";
import { applyChange, figures, verdict } from "../src/domain/rules";
import { offWool, prop } from "./helpers";

describe("a yes to only some of the changes", () => {
  it("starts from a season that holds", () => {
    expect(figures(samplePlan()).short).toEqual([]);
    expect(figures(samplePlan()).groupsWithoutCheap).toEqual([]);
  });

  it("is fine for all of them and not for half", () => {
    const all = offWool();
    const after = all.reduce((items, p) => applyChange(items, p), samplePlan());
    expect(figures(after).short).toEqual([]);
    const half = applyChange(samplePlan(), all[0]);
    expect(figures(half).short.map((s) => s.fabric)).toEqual(["wool blend"]);
  });

  it("names the changes that one change needs beside it", () => {
    const [a, b, c] = offWool();
    expect(verdict(samplePlan(), a, [b, c])).toMatchObject({ state: "with", with: [2, 3] });
  });

  it("blocks it and says why when a needed change was refused", () => {
    const [a, b] = offWool();
    const v = verdict(samplePlan(), a, [b]);
    expect(v.state).toBe("blocked");
    expect(v.why).toContain("wool blend");
  });

  it("couples a later delivery with the fabric that arrives then", () => {
    const toLinen = prop(1, 14, "fabric", "linen blend");
    const later = prop(2, 14, "month", 3);
    expect(verdict(samplePlan(), toLinen, [later])).toMatchObject({ state: "with", with: [2] });
    expect(verdict(samplePlan(), toLinen, []).why).toContain("arrives");
  });

  it("is worked out again on the plan as it now stands", () => {
    const p = prop(1, 18, "price", 55);
    const cut = prop(2, 13, "price", 49);
    expect(verdict(samplePlan(), p, [cut])).toMatchObject({ state: "with", with: [2] });
    const changed = applyChange(samplePlan(), cut);
    expect(verdict(changed, p, [])).toMatchObject({ state: "ok", with: [] });
    const taken = applyChange(samplePlan(), prop(3, 18, "price", 59));
    expect(verdict(taken, p, []).why).toMatch(/changed/);
  });
});

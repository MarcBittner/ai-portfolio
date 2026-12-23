import { describe, expect, it } from "vitest";
import { CATALOGS, Design } from "../shared/catalog.js";
import { parseDesign, parts, price, problems } from "../shared/engine.js";

const base: Design = { wallWidth: 96, height: 96, depth: 24, sections: [{ kind: "shelves", width: 34 }, { kind: "drawers", width: 24 }] };
const v1 = CATALOGS["2026.1"], v2 = CATALOGS["2026.2"];

describe("fit rules", () => {
  it("accepts a design on the old catalog that the new one rejects", () => {
    expect(problems(base, v1)).toEqual([]);
    expect(problems(base, v2).map((p) => p.section)).toEqual([0]);
  });
  it("counts panels against the wall", () => {
    const tight: Design = { ...base, wallWidth: 72, sections: [{ kind: "shelves", width: 36 }, { kind: "shelves", width: 36 }] };
    expect(problems(tight, v1)[0].message).toContain('74.25"');
  });
  it("needs depth for hangers", () => {
    expect(problems({ ...base, depth: 16, sections: [{ kind: "long-hang", width: 24 }] }, v1)).toHaveLength(1);
  });
});

describe("price and geometry", () => {
  it("applies dealer markup", () => {
    expect(price(base, v1, 0.5)).toBeGreaterThan(price(base, v1, 0));
  });
  it("keeps every part inside the wall", () => {
    for (const p of parts(base)) expect(Math.abs(p.x) + p.w / 2).toBeLessThanOrEqual(base.wallWidth / 2);
  });
  it("rejects malformed input", () => {
    expect(() => parseDesign({ ...base, height: "tall" })).toThrow();
    expect(() => parseDesign({ ...base, sections: [{ kind: "sauna", width: 24 }] })).toThrow();
  });
});

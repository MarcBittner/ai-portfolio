import { describe, expect, it } from "vitest";
import { analyze } from "../src/analyze.js";
import { parseDxf } from "../src/dxf.js";
import { gasketStack, judge } from "../src/engineering.js";
import { diffHoles, thinLigaments } from "../src/geometry.js";
import { parseCsv } from "../src/ingest.js";
import { checkDraft, templateNote, writeNote } from "../src/note.js";
import { seedDrawings, seedProduction } from "../src/seed.js";

const d = seedDrawings();
const { parts, measurements } = seedProduction();
const result = analyze(d.A, d.B, parts, measurements);
const byId = Object.fromEntries(result.parts.map((p) => [p.serial, p]));

describe("drawings", () => {
  it("reads holes and callouts and leaves the outline out", () => {
    const a = parseDxf(d.A);
    expect(a.holes.every((h) => h.dia < 25)).toBe(true);
    expect(a.callouts.TUBE_HOLE_DIA).toMatchObject({ nominal: 19.3, plus: 0.15, minus: 0.1 });
  });
  it("rejects a file that is not DXF, and one missing a callout", () => {
    expect(() => parseDxf("hello")).toThrow(/pairs/);
    expect(() => parseDxf(d.A.replace(/GROOVE_DEPTH.*\n/, "nothing\n"))).toThrow(/GROOVE_DEPTH/);
  });
  it("finds the moved drain hole and the thin wall it causes", () => {
    expect(result.holeChanges.moved).toHaveLength(1);
    expect(result.holeChanges.added).toHaveLength(0);
    expect(result.ligaments.length).toBeGreaterThan(0);
    expect(result.ligaments[0]!.gap).toBeLessThan(4);
    expect(thinLigaments(parseDxf(d.A).holes, 4, 0.15)).toHaveLength(0);
  });
  it("finds the same thin walls as checking every pair", () => {
    const holes = parseDxf(d.B).holes;
    let pairs = 0;
    holes.forEach((a, i) => holes.slice(i + 1).forEach((b) => { if (Math.hypot(a.x - b.x, a.y - b.y) - (a.dia + b.dia) / 2 - 0.08 < 4) pairs++; }));
    expect(result.ligaments).toHaveLength(pairs);
  });
  it("reports added and removed holes", () => {
    const h = (x: number) => ({ x, y: 0, dia: 10, layer: "t" });
    const diff = diffHoles([h(0), h(100)], [h(0), h(200)]);
    expect([diff.added.length, diff.removed.length]).toEqual([1, 1]);
  });
});

describe("parts", () => {
  it("separates rework from engineering review from parts already tubed", () => {
    expect(byId["TS-1045"]!.disposition).toBe("rework");
    expect(byId["TS-1047"]!.disposition).toBe("engineering review");
    expect(byId["TS-1043"]!.disposition).toBe("tubes in: review");
    expect(byId["TS-1048"]!.disposition).toBe("pass");
    expect(byId["TS-1045"]!.failsA).toHaveLength(0);
  });
  it("treats a small hole as reamable and a large one as not", () => {
    const c = { key: "TUBE_HOLE_DIA" as const, nominal: 19.3, plus: 0.08, minus: 0.05 };
    expect(judge("TUBE_HOLE_DIA#1", 19.2, c)?.action).toBe("rework");
    expect(judge("TUBE_HOLE_DIA#1", 19.45, c)?.action).toBe("review");
    expect(judge("TUBE_HOLE_DIA#1", 19.38, c)).toBeNull();
  });
  it("stacks the gasket joint worst case and RSS", () => {
    const s = gasketStack({ key: "GROOVE_DEPTH", nominal: 5.2, plus: 0.1, minus: 0.05 });
    expect(s.nominal).toBeCloseTo(2.275);
    expect(s.worstMin).toBeCloseTo(1.95);
    expect(s.verdict).toBe("rss only");
  });
});

describe("inspection file and change note", () => {
  it("accepts good rows and says why it rejects the others", () => {
    const { rows, rejected } = parseCsv("serial,feature,value\nTS-1045,GROOVE_DEPTH,5.22\nTS-9999,GROOVE_DEPTH,5\nTS-1042,GROOVE_DEPTH,0.2 in", new Set(["TS-1045", "TS-1042"]));
    expect(rows).toHaveLength(1);
    expect(rejected.map((r) => r.line)).toEqual([3, 4]);
  });
  it("passes its own template and rejects a draft that drops a serial or invents one", async () => {
    const good = templateNote(result);
    expect(checkDraft(good, result)).toBeNull();
    expect(checkDraft(good.replace("TS-1045", "that one"), result)).toMatch(/TS-1045/);
    expect(checkDraft(good + " TS-7777", result)).toMatch(/TS-7777/);
    expect(await writeNote(result, async () => ({ text: "All good.", label: "m" }))).toMatchObject({ source: "template" });
    expect(await writeNote(result, async () => ({ text: good, label: "m" }))).toMatchObject({ source: "model" });
    expect((await writeNote(result, async () => { throw new Error("down"); })).source).toBe("template");
  });
});

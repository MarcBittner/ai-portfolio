import type { FeatureCollection } from "geojson";
import { describe, expect, it } from "vitest";
import type { Decision, Fact, Note, Reading } from "./types";
import { decidedBy, has, marked, overlap, records, report, slip } from "./view";

const b64 = (...bytes: number[]) => btoa(String.fromCharCode(...bytes));
const fact = (more: Partial<Fact>) => ({ kind: "bank", quote: "left bank", ...more }) as Fact;
const decision = (more: Partial<Decision>) => ({
  state: "placed", asset: "C-2", reason: "", question: null, relax: [], could: [], rivals: [], nearest: null,
  clauses: [fact({ kind: "phone", quote: "" }), fact({})], ...more,
}) as Decision;
const reading = { status: "blocked", clauses: [], ignored: [], label: "Fixed rules" } as unknown as Reading;
const note: Note = { id: "1", text: "Pipe is blocked, left bank.", fix: null };
const map = { type: "FeatureCollection", features: [
  { type: "Feature", properties: { id: "C-2", kind: "culvert" }, geometry: { type: "Point", coordinates: [10, 45] } },
] } as FeatureCollection;

describe("shaded area", () => {
  it("keeps only the cells that every fact covers, first bit first", () => {
    const area = overlap([b64(0b11110000), null, b64(0b00111100)])!;
    expect([...Array(8).keys()].filter((i) => has(area, i))).toEqual([2, 3]);
    expect(overlap([null])).toBeNull();
  });
});

describe("the crew's words", () => {
  it("marks quoted words and keeps the text whole", () => {
    const parts = marked(note.text, [{ quote: "left bank" }, { quote: "Pipe" }, { quote: "not there" }]);
    expect(parts.filter((p) => p.used).map((p) => p.text)).toEqual(["Pipe", "left bank"]);
    expect(parts.map((p) => p.text).join("")).toBe(note.text);
  });
});

describe("who decided", () => {
  it("names the fact a person set aside, in the button and in the record", () => {
    const d = decision({});
    expect(slip(d, { clauses: [0], assets: ["C-2"], ask: "" })).toBe("Crew was not next to it: pin C-2");
    expect(slip(d, { clauses: [1], assets: ["C-2", "C-3"], ask: "" })).toBe("“left bank” was a slip: 2 assets left");
    expect(decidedBy(d, { answers: [], dropped: [1] })).toBe("Person: set aside “left bank”");
    expect(decidedBy(d, { answers: [{ key: "road", value: null }], dropped: [] })).toBe("Facts agree");
  });
});

describe("records and report", () => {
  const open = decision({ asset: null, state: "ask", question: { key: "road", text: "Which road is it on?", options: [] } });
  const done = [{ note, reading, decision: decision({}), work: { answers: [], dropped: [] } },
    { note: { ...note, text: "By the creek" }, reading, decision: open, work: { answers: [], dropped: [] } }];
  it("holds a point only for notes with a pin", () => {
    const out = records(done, map);
    expect(out.features).toHaveLength(1);
    expect(out.features[0]).toMatchObject({ geometry: { coordinates: [10, 45] }, properties: { asset: "C-2", problem: "blocked" } });
  });
  it("carries the open question of the others", () => {
    expect(report(done)).toContain("1 of 2 crew notes have a pin.");
    expect(report(done)).toContain("“By the creek” Ask: Which road is it on?");
    const lost = { ...done[1], decision: decision({ asset: null, state: "none", reason: "Someone has to look on site." }) };
    expect(report([lost])).toContain("“By the creek” Someone has to look on site.");
  });
});

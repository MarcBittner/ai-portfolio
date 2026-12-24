import { describe, expect, it } from "vitest";
import type { Lever } from "./types";
import { applied, changes, frame, ticks, useful } from "./view";
import { exact, money, pc, say, share, WORDS } from "./words";

const lever = (x: Partial<Lever>): Lever => ({ kind: "add", target: "data", value: 2, holds: 0.6, gain: 0.2, cost: 0, weeks: 0, possible: 1, ...x });

describe("plan changes", () => {
  it("applies a move and takes back only that one", () => {
    let plan = applied({ known: { sources: 1 } }, lever({}));
    plan = applied(plan, lever({ kind: "cut", target: "report", value: null }));
    expect(plan).toEqual({ known: { sources: 1 }, people: { data: 2 }, cut: ["report"] });
    const back = changes(plan).find((c) => c.key === "people:data")!.undo;
    expect(back).toEqual({ known: { sources: 1 }, people: {}, cut: ["report"] });
  });
  it("does not cut the same work twice", () => {
    const x = lever({ kind: "cut", target: "report", value: null });
    expect(applied(applied({}, x), x).cut).toEqual(["report"]);
  });
  it("shows moves that help or save money, not the rest", () => {
    expect(useful([lever({}), lever({ gain: -0.1 }), lever({ gain: 0, cost: -7000 }), lever({ gain: 0, cost: -10 })])).toHaveLength(2);
  });
});

describe("chart", () => {
  it("keeps every dot and both limits inside", () => {
    const f = frame([{ weeks: 10, cost: 100, ok: true, chance: 1, answers: [] }], 20, 300);
    expect(f.x0).toBeLessThan(10); expect(f.x1).toBeGreaterThan(20); expect(f.y1).toBeGreaterThan(300);
  });
  it("puts ticks on round numbers", () => expect(ticks(13, 31, 4)).toEqual([15, 20, 25, 30]));
});

describe("words", () => {
  it("writes money and percent the way each language does", () => {
    expect(money(293349, "en")).toBe("$293,300");
    expect(money(7326, "en")).toBe("$7,300");
    expect(exact(390000, "fr").replace(/\s/g, " ")).toBe("390 000 $");
    expect(share(0.41, "fr").replace(/\s/g, " ")).toBe("41 %");
  });
  it("never rounds a doubt away", () => { expect(pc(0.998)).toBe(99); expect(pc(0.001)).toBe(1); expect(pc(1)).toBe(100); expect(pc(0.797)).toBe(79); expect(pc(0.8)).toBe(80); });
  it("falls back to the only language the file has", () => expect(say({ label: "Load", label_fr: "" }, "label", "fr")).toBe("Load"));
  it("has the same words in both languages", () => {
    expect(Object.keys(WORDS.fr)).toEqual(Object.keys(WORDS.en));
    for (const k of ["verdict", "source", "checks"] as const) expect(Object.keys(WORDS.fr[k])).toEqual(Object.keys(WORDS.en[k]));
  });
});

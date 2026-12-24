import { describe, expect, it } from "vitest";
import { bestMove, planLanguage } from "./plan";
import { SETTINGS } from "./sample";
import type { Incident, Read, Stream, Template } from "./types";

const s = (id: string, x: Partial<Stream>): Stream => ({
  id, partner: "P", letter: id, language: "Spanish", stakes: "action", volume: 100, readMin: 6, handMin: 30,
  fixed: 0, templateHours: 0, version: "B", unread: 0, ...x,
});
const clean = (stream: string, letters: number): Read =>
  ({ stream, date: "2027-02-01", version: "B", reviewer: "R1", qualified: true, letters, serious: 0, note: "" });
const plan = (hours: number, streams: Stream[], reads: Read[] = [], incidents: Incident[] = [], templates: Record<string, Template> = {}) =>
  planLanguage("Spanish", { streams, reads, incidents, templates, settings: { ...SETTINGS, hours: { Spanish: hours } } });

describe("reviewer hours of one language", () => {
  // Rights: 50 letters x 6 min = 5 h. Action: 100 x 6 min = 10 h. With 8 h the action letters get 3 h = 30 letters.
  it("serves letters about rights first and says how many letters wait", () => {
    const p = plan(8, [s("a", {}), s("r", { stakes: "rights", volume: 50 })]);
    expect(p.need).toBeCloseTo(15);
    expect(p.jobs.map((j) => [j.stream.id, j.done, j.waiting])).toEqual([["r", 50, 0], ["a", 30, 70]]);
    expect(p.waiting).toBe(70);
  });
  // 29 letters x 6 min = 2.9 h keeps 300 letters moving, so a spot check goes before single reads.
  it("a spot check comes first because it frees all its letters", () => {
    const p = plan(3, [s("r", { stakes: "rights", volume: 50 }), s("a", { volume: 300 })], [clean("a", 149)]);
    expect(p.jobs[0]).toMatchObject({ kind: "spot", waiting: 0 });
    expect(p.jobs[1]).toMatchObject({ kind: "read", done: 1, waiting: 49 });
  });
  it("a spot check that does not fit holds the whole stream", () => {
    expect(plan(2, [s("a", { volume: 300 })], [clean("a", 149)]).waiting).toBe(300);
  });
  // Error found: 40 sent letters x 6 min = 4 h to re-read, then by hand 100 x 30 min = 50 h. 9 h leave 5 h = 10 letters.
  it("letters already sent with a known error are re-read before anything else", () => {
    const p = plan(9, [s("a", {})], [clean("a", 500)], [{ stream: "a", what: "x", version: "B", toReread: 40, found: null }]);
    expect(p.jobs.map((j) => [j.kind, j.done, j.waiting])).toEqual([["reread", 40, 0], ["hand", 10, 90]]);
  });
  it("once they are re-read that work is gone", () => {
    const p = plan(9, [s("a", {})], [], [{ stream: "a", what: "x", version: "B", toReread: 40, found: 2 }]);
    expect(p.jobs.map((j) => j.kind)).toEqual(["hand"]);
  });
});

describe("a fixed text instead of AI", () => {
  const r = s("r", { stakes: "rights", volume: 100, fixed: 80, templateHours: 4 });
  // Read all: 10 h. With a template: 4 h once, then 20 letters x 6 min = 2 h. First week 6 h, later 2 h.
  it("costs hours once and removes the fixed letters from review", () => {
    const planned = plan(20, [r], [], [], { r: "planned" });
    expect(planned.need).toBeCloseTo(6);
    expect(plan(20, [r], [], [], { r: "ready" }).need).toBeCloseTo(2);
  });
  it("is advised when hours are short, with its payback", () => {
    const input = { streams: [r, s("x", { stakes: "rights", volume: 20 })], reads: [], incidents: [], templates: {}, settings: { ...SETTINGS, hours: { Spanish: 6 } } };
    const m = bestMove("Spanish", input);
    expect(m).toMatchObject({ stream: { id: "r" }, saves: 8, cost: 4 });
    expect(m!.waitingNow).toBe(60);
    expect(m!.waitingAfter).toBe(0);
  });
  // 2 h reach 20 of 40 rights letters (6 min). Fixing "r" frees 20 of them, fixing "big" would move more letters, but none about rights.
  it("puts letters about rights before a larger pile of reminders", () => {
    const streams = [s("r2", { stakes: "rights", volume: 40, fixed: 50, templateHours: 9 }), s("big", { volume: 500, fixed: 90, templateHours: 1 })];
    expect(bestMove("Spanish", { streams, reads: [], incidents: [], templates: {}, settings: { ...SETTINGS, hours: { Spanish: 2 } } })!.stream.id).toBe("r2");
  });
  it("is not advised when nothing waits, or when it would not help", () => {
    expect(bestMove("Spanish", { streams: [r], reads: [], incidents: [], templates: {}, settings: { ...SETTINGS, hours: { Spanish: 40 } } })).toBeNull();
    expect(bestMove("Spanish", { streams: [s("x", { stakes: "rights" })], reads: [], incidents: [], templates: {}, settings: { ...SETTINGS, hours: { Spanish: 1 } } })).toBeNull();
  });
  it("a template whose translation does not fit this week leaves its letters waiting", () => {
    expect(plan(3, [r], [], [], { r: "planned" }).waiting).toBe(80);
  });
});

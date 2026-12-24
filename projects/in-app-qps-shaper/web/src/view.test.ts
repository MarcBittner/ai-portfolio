import { describe, expect, it } from "vitest";
import type { Replay } from "./types";
import { decisionText, defaults, fromHash, headline, meanOf, toHash, worstLoss } from "./view";

const replay = (now: number, learner: number[], aware: number[]): Replay => ({
  minutes: now, gate: [], held: 0, decided: 1, buyers: [{ name: "B", buys: "", cap: 50, offered: 200, cut: 1.5, rows: [], diagnosis: [] }],
  policies: [{ name: "Even", revenue: learner.map((v) => v / 2) }, { name: "L", revenue: learner }, { name: "A", revenue: aware }],
});
const minutes = (...parts: [number, number][]) => parts.flatMap(([n, v]) => Array<number>(n).fill(v));

describe("address", () => {
  it("keeps the settings through a reload", () => {
    const s = { ...defaults, caps: [70, 40, 25] as [number, number, number], retest: 0.05, incident: "pause" as const, now: 60 as const, buyer: 2 as const };
    expect(fromHash(toHash(s))).toEqual(s);
  });
  it("falls back on nonsense", () => {
    expect(fromHash("#caps=a,b&retest=9&incident=x&now=33&buyer=7")).toEqual(defaults);
    expect(fromHash("#caps=0,999,-4&retest=NaN")).toEqual(defaults);
  });
  it("shows a quiet hour only up to its incident", () => {
    expect(fromHash("#incident=none&now=60").now).toBe(20);
  });
});

describe("headline", () => {
  it("compares the last five minutes with the quiet part", () => {
    expect(meanOf([1, 1, 5, 5], 2, 4)).toBe(5);
    const fell = replay(40, minutes([20, 10], [20, 8]), minutes([20, 10], [20, 8]));
    expect(headline(fell, { ...defaults, incident: "sdk", now: 40 })).toContain("20% less");
    const after = replay(60, minutes([20, 10], [20, 8], [20, 8.7]), minutes([20, 10], [20, 8], [20, 10]));
    const text = headline(after, { ...defaults, incident: "sdk", now: 60 });
    expect(text).toContain("still earns 13% less");
    expect(text).toContain("back to normal");
    expect(text).toContain("a gap of $78 an hour");
  });
  it("says the cap moved only when it did", () => {
    const at = (cut: number, now: number) => {
      const r = replay(40, minutes([20, 10], [20, now]), minutes([20, 10], [20, now]));
      r.buyers[0].cut = cut;
      return headline(r, { ...defaults, incident: "sdk", now: 40 });
    };
    expect(at(1.5, 8)).toContain("moved the cap");
    expect(at(0, 8)).not.toContain("moved the cap");
    expect(at(1.5, 10)).toContain("about as much as before");
  });
  it("names no gap when both are back", () => {
    const both = replay(60, minutes([20, 10], [20, 8], [20, 9.8]), minutes([20, 10], [20, 8], [20, 10]));
    expect(headline(both, { ...defaults, incident: "sdk", now: 60 })).not.toContain("gap");
  });
});

it("reports the worst loss of a retest share", () => {
  expect(worstLoss([[100, 70], [95, 90], [80, 100]], 1)).toBe(10);
});

it("explains a decision with the numbers it rests on", () => {
  const d = { buyer: "B", refused: "", chance: 0, value: 0.1, cut: 1.5, missing: true, known: true, guess: false };
  expect(decisionText(d)).toContain("Dropped");
  expect(decisionText({ ...d, chance: 1, value: 2.8, missing: false })).toContain("Sent");
  expect(decisionText(d)).toContain("Requests like this earn");
  expect(decisionText({ ...d, guess: true })).toContain("is a guess");
  expect(decisionText({ ...d, known: false })).toContain("no traffic");
});

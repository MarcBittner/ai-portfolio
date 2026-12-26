import { describe, expect, it } from "vitest";
import { makeBrief, toMarkdown } from "./brief";
import { replay, tally, unwatched } from "./engine";
import { TRIAGE } from "./files";
import { DEFAULT_LIMITS as L } from "./guidelines";
import { CURRENT_RULE, DEFAULT_GUARDRAILS as G, catchers, readingTest, wavedThrough } from "./rules";
import { changeSentence, ruleLines, verdict } from "./words";
import type { Rule } from "./types";

const PASSING: Rule = { ...CURRENT_RULE, disagree: true, ask: "decisive", stale: true, confirmDeclines: true };
const file = (id: string) => TRIAGE.find((s) => s.id === id)!;

describe("the reading test", () => {
  // By hand: 3 of the 25 questions met a wrong first decision (Marlow, Calder, Ironbridge); Calder was waved through.
  // In use now: 7 let through + 1 waved = 8 wrong. The new rule saves 10, so it needs 3 read to get to 7 wrong.
  it("says how many questions underwriters must really read for the new rule to pay off", () => {
    expect(readingTest(TRIAGE, PASSING, L)).toEqual({ saves: 10, wavedNow: 1, savesNow: 3, wrongNow: 8, mustRead: 3, expectedWrong: 3 });
  });
  it("sets no bar the rule cannot reach", () => {
    expect(readingTest(TRIAGE, { ...PASSING, lowConfidence: false, disagree: false, stale: false, confirmDeclines: false }, L)).toMatchObject({ saves: 0, mustRead: null });
  });
});

it("counts the question that was asked and waved through", () => {
  expect(wavedThrough(TRIAGE, tally(TRIAGE, CURRENT_RULE, L)).map((s) => s.id)).toEqual(["calder"]);
  expect(toMarkdown(makeBrief({ rule: PASSING, exception: {}, limits: L, guardrails: G }))).toContain("1 more wrong decision was asked about and waved through, so 8 went wrong.");
});

it("names the facts whose sources differ while the rule does not watch for it", () => {
  expect(unwatched(file("larkspur"), CURRENT_RULE)).toEqual(["ops"]);
  expect(unwatched(file("larkspur"), PASSING)).toEqual([]);
  expect(unwatched(file("alder"), CURRENT_RULE)).toEqual([]);
});

it("names the switches that would have caught a file", () => {
  expect(catchers(file("larkspur"), CURRENT_RULE, L)).toEqual(["disagree"]);
  expect(catchers(file("harbor-street"), CURRENT_RULE, L)).toEqual(["stale"]);
  expect(catchers(file("tidewell"), CURRENT_RULE, L)).toEqual(["brokerOnly", "confirmDeclines"]);
});

it("says what a change did, by name", () => {
  const [a, b] = [CURRENT_RULE, { ...CURRENT_RULE, disagree: true }].map((r) => tally(TRIAGE, r, L));
  expect(changeSentence(TRIAGE, a, b)).toBe(
    "That change catches Larkspur Metalworks, Osprey Landing Inn, Juniper Cold Storage and Pinecrest Event Hall. Questions go from 25 to 29.",
  );
  expect(changeSentence(TRIAGE, b, a)).toContain("That change lets 4 more wrong decisions through");
  const fewer = tally(TRIAGE, { ...CURRENT_RULE, ask: "decisive" }, L);
  expect(changeSentence(TRIAGE, a, fewer)).toBe("That change lets nothing new through. Questions go from 25 to 6.");
  expect(changeSentence(TRIAGE, a, a)).toBe("That change makes no difference on these 24 files.");
});

it("gives the verdict with the limit that breaks", () => {
  expect(verdict(tally(TRIAGE, CURRENT_RULE, L), 24, G)).toEqual({ ok: false, why: ["7 wrong decisions get through. Your limit is 0.", "10.4 questions per 10 files. Your limit is 7."] });
  expect(verdict(tally(TRIAGE, PASSING, L), 24, G)).toEqual({ ok: true, why: [] });
});

describe("the brief", () => {
  const md = toMarkdown(makeBrief({ rule: PASSING, exception: {}, limits: L, guardrails: G }));
  it("carries the rule, the numbers and what they do not prove", () => {
    expect(ruleLines(PASSING)).toHaveLength(6);
    for (const part of ["0 of 24", "11.7%", "at least 3 of the 10", "Renewals", "11 questions per 10 files"]) expect(md).toContain(part);
  });
  it("gives engineers one acceptance case per file, and each one is what the engine does", () => {
    const rows = md.split("\n").filter((l) => l.startsWith("| ") && TRIAGE.some((s) => l.startsWith(`| ${s.insured} |`)));
    expect(rows).toHaveLength(24);
    expect(rows.find((r) => r.includes("Birch Lane"))).toContain("Ask nothing");
    expect(rows.find((r) => r.includes("Tidewell"))).toContain("confirm the decline");
    expect(replay(file("tidewell"), PASSING, L).right).toBe("Quote");
  });
  it("does not call a failing rule ready", () => {
    const bad = toMarkdown(makeBrief({ rule: CURRENT_RULE, exception: {}, limits: L, guardrails: G }));
    expect(bad).toContain("Do not build this rule yet");
    expect(md).toContain("Build it for a test with underwriters");
  });
});

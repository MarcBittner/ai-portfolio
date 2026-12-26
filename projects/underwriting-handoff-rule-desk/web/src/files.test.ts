import { describe, expect, it } from "vitest";
import { tally } from "./engine";
import { RENEWALS, TRIAGE } from "./files";
import { CLASSES, DEFAULT_LIMITS as L } from "./guidelines";
import { CURRENT_RULE, smallestPassing, effect } from "./rules";
import { DEFAULT_GUARDRAILS } from "./rules";
import type { Rule } from "./types";

// Worked out on paper from the files: who is asked what under the rule in use, and under the rule that passes.
const BY_HAND: Record<string, [string, string]> = {
  larkspur: ["roof", "ops"],
  osprey: ["", "roof"],
  "harbor-street": ["sprinklers", "losses"],
  tidewell: ["", "decline"],
  juniper: ["roof", "sprinklers"],
  pinecrest: ["", "ops"],
  marlow: ["losses", "losses"],
  calder: ["tiv", "tiv"],
  "birch-lane": ["sprinklers", ""],
  oakline: ["sprinklers", "sprinklers"],
  brightfuse: ["sprinklers losses", "decline"],
  "fern-street": ["tiv roof", ""],
  "quarry-road": ["roof sprinklers", ""],
  saltmarsh: ["roof", "roof"],
  "copper-kettle": ["roof sprinklers", ""],
  "brook-street": ["losses", ""],
  northfold: ["ops", ""],
  ironbridge: ["tiv", "tiv"],
  delmar: ["tiv", "decline"],
  "summit-ridge": ["sprinklers losses", "decline"],
  alder: ["roof", ""],
  seagrass: ["", "tiv"],
  gulfview: ["sprinklers", ""],
  lantern: ["losses", "losses"],
};
const STEP1: Rule = { ...CURRENT_RULE, disagree: true };
const STEP2: Rule = { ...STEP1, ask: "decisive" };
const STEP3: Rule = { ...STEP2, stale: true };
const PASSING: Rule = { ...STEP3, confirmDeclines: true };
const asked = (rule: Rule) => Object.fromEntries(tally(TRIAGE, rule, L).files.map((f) => [f.id, f.questions.map((q) => q.fact).join(" ")]));
const score = (set: typeof TRIAGE, rule: Rule) => {
  const t = tally(set, rule, L);
  return [t.wrong, t.questions];
};

describe("the 24 new submissions", () => {
  it("ask what the hand count says under the rule in use", () => {
    expect(asked(CURRENT_RULE)).toEqual(Object.fromEntries(Object.entries(BY_HAND).map(([k, v]) => [k, v[0]])));
  });
  it("ask what the hand count says under the passing rule", () => {
    expect(asked(PASSING)).toEqual(Object.fromEntries(Object.entries(BY_HAND).map(([k, v]) => [k, v[1]])));
  });
  it("trade wrong decisions against questions step by step", () => {
    expect([CURRENT_RULE, STEP1, STEP2, STEP3, PASSING].map((r) => score(TRIAGE, r))).toEqual([[7, 25], [3, 29], [3, 10], [1, 12], [0, 16]]);
  });
  it("19 of the 25 questions under the rule in use could not have changed the decision", () => {
    expect(tally(TRIAGE, CURRENT_RULE, L).idle).toBe(19);
    expect(tally(TRIAGE, PASSING, L).idle).toBe(0);
  });
  it("a passing rule puts ten wrong first decisions right", () => expect(tally(TRIAGE, PASSING, L).saved).toBe(10));
  it("says what one switch would do before it is pressed", () => {
    expect(effect(TRIAGE, CURRENT_RULE, { disagree: true }, L)).toEqual({ wrong: -4, questions: 4 });
  });
});

describe("the 10 renewals", () => {
  it("break the budget under the shared rule and pass with one exception", () => {
    expect(score(RENEWALS, PASSING)).toEqual([0, 11]);
    expect(score(RENEWALS, { ...PASSING, otherDays: 365 })).toEqual([0, 4]);
  });
  it("the same exception would let a wrong decision through on new submissions", () => {
    expect(score(TRIAGE, { ...PASSING, otherDays: 365 })).toEqual([1, 15]);
  });
});

describe("the search for the smallest change", () => {
  it("finds the passing rule on new submissions", () => {
    expect(smallestPassing(TRIAGE, CURRENT_RULE, L, DEFAULT_GUARDRAILS)).toMatchObject({ rule: PASSING, passes: true, questions: 16, changes: 4 });
  });
  it("finds the exception on renewals", () => {
    expect(smallestPassing(RENEWALS, PASSING, L, DEFAULT_GUARDRAILS)).toMatchObject({ rule: { ...PASSING, otherDays: 365 }, passes: true, questions: 4, changes: 1 });
  });
  it("says so when no rule keeps both limits, and offers the closest", () => {
    const best = smallestPassing(TRIAGE, CURRENT_RULE, L, { maxWrong: 0, maxPer10: 3 });
    expect(best).toMatchObject({ passes: false, wrong: 0, questions: 16 });
  });
  it("is quick enough to run while someone types", () => {
    const t = performance.now();
    smallestPassing(TRIAGE, CURRENT_RULE, L, DEFAULT_GUARDRAILS);
    expect(performance.now() - t).toBeLessThan(2500);
  });
});

describe("the documents", () => {
  const all = [...TRIAGE, ...RENEWALS];
  it("contain every quote word for word, and every number that was read from it", () => {
    for (const s of all)
      for (const r of s.readings) {
        expect(s.docs[r.doc].lines, s.id).toContain(r.quote);
        if (typeof r.value === "number" && r.value > 0 && r.fact !== "roof") expect(r.quote.replaceAll(",", ""), s.id).toContain(String(r.value));
        if (r.fact === "ops") expect(CLASSES.map((c) => c.name)).toContain(r.value);
      }
  });
  it("have 24 and 10 different businesses", () => {
    expect([TRIAGE.length, RENEWALS.length, new Set(all.map((s) => s.insured)).size]).toEqual([24, 10, 34]);
  });
});

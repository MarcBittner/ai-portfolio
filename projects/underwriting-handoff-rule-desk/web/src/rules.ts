import { replay, tally, type Tally } from "./engine";
import type { Guardrails, Limits, Rule, Submission } from "./types";

/** Ask about every fact the agent is less than 80% sure of; watch nothing else. */
export const CURRENT_RULE: Rule = {
  lowConfidence: true,
  threshold: 80,
  disagree: false,
  stale: false,
  lossDays: 90,
  otherDays: 180,
  brokerOnly: false,
  ask: "every",
  confirmDeclines: false,
};

export const DEFAULT_GUARDRAILS: Guardrails = { maxWrong: 0, maxPer10: 7 };

export interface Found {
  rule: Rule;
  passes: boolean;
  wrong: number;
  questions: number;
  changes: number;
}

const SEARCHED = ["lowConfidence", "disagree", "stale", "brokerOnly", "confirmDeclines", "ask", "otherDays"] as const;

export const per10 = (questions: number, files: number) => (10 * questions) / files;
export const keeps = (t: { wrong: number; questions: number }, files: number, g: Guardrails) =>
  t.wrong <= g.maxWrong && per10(t.questions, files) <= g.maxPer10;

/** Tries every mix of switches. Among the rules that keep both limits: fewest changes, then fewest questions. */
export function smallestPassing(set: Submission[], from: Rule, l: Limits, g: Guardrails): Found {
  let rules: Rule[] = [from];
  const flip = (key: keyof Rule, values: (r: Rule) => unknown[]) => {
    rules = rules.flatMap((r) => values(r).map((v) => ({ ...r, [key]: v }) as Rule));
  };
  for (const key of ["lowConfidence", "disagree", "stale", "brokerOnly", "confirmDeclines"] as const) flip(key, () => [false, true]);
  flip("ask", () => ["every", "decisive"]);
  flip("otherDays", (r) => (r.stale ? [...new Set([r.otherDays, 180, 365])] : [r.otherDays]));
  const found = rules.map((rule): Found => {
    const t = tally(set, rule, l);
    const changes = SEARCHED.filter((k) => rule[k] !== from[k]).length;
    return { rule, passes: keeps(t, set.length, g), wrong: t.wrong, questions: t.questions, changes };
  });
  const pool = found.some((f) => f.passes) ? found.filter((f) => f.passes) : found;
  const cost = (f: Found) => (f.passes ? [0, f.changes, f.questions] : [f.wrong, f.questions, f.changes]);
  return pool.reduce((a, b) => {
    const [x, y] = [cost(a), cost(b)];
    const i = x.findIndex((v, j) => v !== y[j]);
    return i >= 0 && y[i] < x[i] ? b : a;
  });
}

/** What one change to the rule would do to the two numbers that count. */
export function effect(set: Submission[], rule: Rule, change: Partial<Rule>, l: Limits) {
  const [a, b] = [tally(set, rule, l), tally(set, { ...rule, ...change }, l)];
  return { wrong: b.wrong - a.wrong, questions: b.questions - a.questions };
}

export type Switch = "lowConfidence" | "disagree" | "stale" | "brokerOnly" | "confirmDeclines";

/** Which switches, turned on alone, would have stopped this file from going out wrong. */
export const catchers = (s: Submission, rule: Rule, l: Limits): Switch[] =>
  (["lowConfidence", "disagree", "stale", "brokerOnly", "confirmDeclines"] as const).filter((k) => !rule[k] && !replay(s, { ...rule, [k]: true }, l).wrong);

/** Files where the question was asked and an underwriter confirmed the wrong value all the same. */
export const wavedThrough = (set: Submission[], t: Tally): Submission[] => set.filter((s, i) => t.files[i].saved && s.waved);

export interface ReadingTest {
  /** Questions under the rule that put a wrong first decision right, if they are read. */
  saves: number;
  /** The same count for the rule in use, and how many of those were waved through. */
  savesNow: number;
  wavedNow: number;
  wrongNow: number;
  /** Fewest of `saves` that must be read for fewer wrong decisions than now. null: not even all of them would do. */
  mustRead: number | null;
  /** Wrong decisions to expect if underwriters wave through the same share as now. */
  expectedWrong: number;
}

/** The replay assumes that people read the question. This works out what follows when they do not. */
export function readingTest(set: Submission[], rule: Rule, l: Limits): ReadingTest {
  const now = tally(set, CURRENT_RULE, l);
  const next = tally(set, rule, l);
  const wavedNow = wavedThrough(set, now).length;
  const wrongNow = now.wrong + wavedNow;
  const need = Math.max(0, next.wrong + next.saved - wrongNow + 1);
  const share = now.saved ? wavedNow / now.saved : 0;
  return {
    saves: next.saved,
    savesNow: now.saved,
    wavedNow,
    wrongNow,
    mustRead: need > next.saved || next.wrong >= wrongNow ? null : need,
    expectedWrong: next.wrong + Math.round(next.saved * share),
  };
}

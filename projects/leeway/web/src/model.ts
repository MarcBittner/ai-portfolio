export type Verdict = "run_alone" | "suggest" | "do_not" | "no_data";

export const VERDICT: Record<Verdict, { word: string; short: string }> = {
  run_alone: { word: "May run alone", short: "Run alone" },
  suggest: { word: "Suggest to a person", short: "Suggest" },
  do_not: { word: "Do not automate", short: "Do not" },
  no_data: { word: "Not enough data", short: "No data" },
};

export type Share = { n: number; approved: number };
export type Baseline = { precision: number; floor: number; n: number; errors: number };
export type Case = { id: string; year: number | null; approved: boolean; facts: string; attrs: Record<string, string> };

export type Row = {
  type: string;
  kind: "model" | "keyword";
  verdict: Verdict;
  why: string;
  covered: number;
  right: number;
  errors: number;
  precision: number | null;
  floor: number;
  floor_many?: number;
  later_cases: number;
  later_with_facts: number;
  train_cases: number;
  coverage: number;
  approve_all: Baseline;
  approve_every: Baseline;
  approve_every_case: boolean;
  passes_strict: boolean;
  more_cases: number | null;
};

export type MapData = {
  name: string;
  publisher: string;
  page: string;
  about: string;
  generated: boolean;
  target: number;
  strict: number;
  types: Row[];
  types_total: number;
  types_tested: number;
  later_cases: number;
  earlier_cases: number;
  later_without_facts: number;
  built: string;
  split: { train_years?: number[]; test_years?: number[]; test_hash_share?: number };
  ingest: { rows_read: number; rejected: Record<string, number> };
};

export type Condition = { condition: string; holds: boolean };
export type Criterion = { key: string; question: string; quote?: string | null; case_id?: string | null };
export type Proposal = { question: string; phrases: string[]; effect: "require" | "exclude" | "also_allow"; note: string };
export type Score = { covered: number; right: number; precision: number | null; floor: number; verdict: Verdict; why: string };

export type TypeData = Omit<Row, "type"> & {
  type: string;
  rule: { paths: { when: Condition[]; train_n: number; train_approved: number }[]; train_n: number; train_approved: number };
  rule_text: string[][];
  criteria: Criterion[];
  keyword_comparison: { covered: number; precision: number | null; floor: number; verdict: Verdict } | null;
  error_cases: Case[];
  right_cases: Case[];
  pairs: { similarity: number; rule_would_approve_denied: boolean; denied_case: Case; approved_case: Case }[];
  facts_bias: { later_with: Share; later_without: Share; earlier_with: Share };
  years: ({ year: number } & Share)[];
};

export const pct = (x: number | null | undefined, digits = 0) => (x === null || x === undefined ? "n/a" : `${(x * 100).toFixed(digits)} %`);
export const num = (x: number) => Math.round(x).toLocaleString("en-US");
export const dec = (x: number) => x.toFixed(3);
export const shortName = (t: string) => t.replace("Pharmacy / ", "").replace("Diag Imag & Screen / ", "").replace("Pain Management / ", "");

export type Money = { alone: number; minutes: number; cost: number };
/** What the covered cases are worth on the visitor's own two numbers. */
export function worth(rows: Row[], minutes: number, costPerCase: number): Money & { hours: number; errorsBound: number } {
  const green = rows.filter((r) => r.verdict === "run_alone");
  const alone = green.reduce((s, r) => s + r.covered, 0);
  return { alone, minutes: alone * minutes, cost: alone * costPerCase, hours: (alone * minutes) / 60, errorsBound: green.reduce((s, r) => s + r.covered * (1 - r.floor), 0) };
}

export const counts = (rows: Row[], minLater = 30) => {
  const shown = rows.filter((r) => r.later_cases >= minLater);
  const n = (v: Verdict) => shown.filter((r) => r.verdict === v).length;
  return { run_alone: n("run_alone"), suggest: n("suggest"), do_not: n("do_not"), no_data: n("no_data"), shown: shown.length };
};

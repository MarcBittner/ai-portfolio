/** "no_ai": approving every case already passes, so no rule or model earned anything. Never counted as run_alone. */
export type Verdict = "run_alone" | "no_ai" | "suggest" | "do_not" | "no_data";

export const VERDICT: Record<Verdict, { word: string; short: string }> = {
  run_alone: { word: "May run alone", short: "Run alone" },
  no_ai: { word: "Approve without review: no AI needed", short: "No AI needed" },
  suggest: { word: "Suggest to a person", short: "Suggest" },
  do_not: { word: "Do not automate", short: "Do not" },
  no_data: { word: "Not enough data", short: "No data" },
};

export type Share = { n: number; approved: number };
export type Baseline = { precision: number; floor: number; n: number; errors: number };
export type Case = { id: string; year: number | null; approved: boolean; facts: string; attrs: Record<string, string> };

export type Row = {
  type: string;
  label?: string;
  train_cases: number;
  left_out?: { n: number; approved: number } | null;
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
export type Proposal = { question: string; key?: string; answer?: "yes" | "no"; phrases: string[]; effect: "require" | "exclude" | "also_allow"; note: string };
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

export const label = (r: { type: string; label?: string }) => r.label ?? shortName(r.type);
export const lower = (s: string) => (/^[A-Z][a-z]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);

export type Money = { alone: number; earned: number; noAi: number; minutes: number; cost: number };
/** What the cases that may skip review are worth on the visitor's own two numbers, split by why they may skip it. */
export function worth(rows: Row[], minutes: number, costPerHour: number): Money & { hours: number; errorsBound: number; from: Row[] } {
  const from = rows.filter((r) => r.verdict === "run_alone" || r.verdict === "no_ai");
  const sum = (v: Verdict) => from.filter((r) => r.verdict === v).reduce((s, r) => s + r.covered, 0);
  const earned = sum("run_alone");
  const noAi = sum("no_ai");
  const alone = earned + noAi;
  const hours = (alone * minutes) / 60;
  return { alone, earned, noAi, minutes: alone * minutes, cost: hours * costPerHour, hours, errorsBound: from.reduce((s, r) => s + r.covered * (1 - r.floor), 0), from };
}

export const counts = (rows: Row[], minLater = 30) => {
  const shown = rows.filter((r) => r.later_cases >= minLater);
  const n = (v: Verdict) => shown.filter((r) => r.verdict === v).length;
  return { run_alone: n("run_alone"), no_ai: n("no_ai"), suggest: n("suggest"), do_not: n("do_not"), no_data: n("no_data"), shown: shown.length };
};

/** The bar a floor has to clear: the target, and what approving everything already gets. */
export const bar = (r: Row, target: number) => Math.max(target, r.approve_all.precision);

/** Kinds whose rule covers later cases and is over 90 % right, smallest gap to the bar first. */
export const nearest = (rows: Row[], target: number) =>
  rows
    .filter((r) => r.verdict === "suggest" && r.covered > 0 && (r.precision ?? 0) > 0.9)
    .sort((a, b) => bar(a, target) - a.floor - (bar(b, target) - b.floor));

export const untested = (rows: Row[]) =>
  rows.filter((r) => r.verdict === "no_data" && r.more_cases !== null && r.more_cases > 0 && r.more_cases <= 1000).sort((a, b) => a.more_cases! - b.more_cases!);

/** The first thing the page says, every number read from the map. */
export function headline(rows: Row[], target: number): string {
  const c = counts(rows);
  const parts = [`${c.run_alone} of ${c.shown} kinds have earned it.`];
  if (c.no_ai === 1) parts.push("One needs no AI at all.");
  if (c.no_ai > 1) parts.push(`${c.no_ai} need no AI at all.`);
  const [near] = nearest(rows.filter((r) => r.later_cases >= 30), target);
  if (near) parts.push(`Nearest: ${lower(label(near))}, ${num(near.right)} of ${num(near.covered)} right.`);
  return parts.join(" ");
}

export type FileName = "nav" | "benchmark" | "distributions" | "errors";
export type Files = Record<FileName, string>;
export type Outcome =
  | "caught" | "missed" | "false alarm" | "error held" | "not tested" | "passed untested" | "pass" | "first day";

export interface Row {
  nav_date: string; fund: string; asset_class: string; nav_per_share: number | null; prior_nav: number | null;
  distribution: number; benchmark_level: number | null; prior_level: number | null; fund_move_bps: number | null;
  benchmark_move_bps: number | null; difference_bps: number | null; tolerance_bps: number;
  result: string; reason: string; known_error: string | null; outcome: Outcome;
}
export interface Counts {
  errors: number; caught: number; missed: number; held: number; false_alarms: number; passed_untested: number;
  not_tested: number; fund_days: number; days: number; false_alarms_a_month: number;
}
export interface Step {
  path: string; value: string | number; text: string; why: string; before: Counts; after: Counts; check: string;
}
export interface Question {
  path: string; value: string | number; status: "ask" | "agreed" | "declined" | "left out"; text: string; asked: string;
  effect: string; check_without?: string;
}
export interface Result {
  check: string; sql: string; rows: Row[]; counts: Counts; warnings: string[];
  gate: { verdict: "ready" | "ready with known gaps" | "not ready"; lines: { ok: boolean; text: string }[]; questions: Question[] };
  plan: { steps: Step[]; notes: string[]; check: string };
}
export interface DraftResult {
  check: string; origins: { path: string; text: string; sentence: string | null }[]; unread: string[]; source: string;
  note: string; differs: string[];
}
export type Answers = Record<string, { value: string | number; answer: "agreed" | "declined" }>;
export interface Pack { verdict: string; files: Record<string, string> }
export interface Sample { requirement: string; files: Files; budget: number }

export type Action = "widen" | "hold" | "narrow";

export interface Loan { reviewer: string; team: string; area: string; hours: number }
export interface Gate { key: string; name: string; ok: boolean; text: string }
export interface Option { to: string; need: number; covered: number; short: number; extra_failures: number | null }
export interface Cell {
  risk: string; size: string; ai: number; ai_failed: number; hand: number; hand_failed: number;
  gap: number | null; weight: number;
}
export interface Comparison {
  raw_ai: number | null; raw_hand: number | null; raw_gap: number | null;
  gap: number | null; low: number | null; high: number | null;
  ai_matched: number; hand_matched: number; ai_unmatched: number; too_young: number;
  cycle_ai: number | null; cycle_hand: number | null; cells: Cell[];
}
export interface Area {
  area: string; today: number; need: number; short: number; after_widening: number; short_after_widening: number;
  readers: { name: string; hours: number }[];
}
export interface Team {
  team: string; scope: number; from: string; to: string; advice: Action; why: string; advice_before_loans: Action;
  gates: Gate[]; options: Partial<Record<Action, Option>>; compare: Comparison;
  skimmed_pct: number; unreviewed_high_risk: string[]; changes_per_week: number; areas: Area[];
}
export interface Person {
  name: string; team: string; hours: number; areas: string[]; lent: number; today: number; planned: number;
  load_pct: number | null; only_reader_of: string[];
}
export interface Rules { margin: number; min_changes: number; pace: number; skim_limit: number; growth: number }
export interface Review {
  as_of: string; scopes: string[]; rules: Rules; teams: Team[]; loans: Loan[]; warnings: string[];
  reviewers: Person[]; failure_window: number;
  org: { growth_pct: number | null; changes: number; teams: number; ai_pct: number; raw_safer: number;
    raw_safer_but_worse: string[]; calls: Record<Action, number> };
}
export interface Decision { action?: Action; reason: string }
export interface Files { changes_csv: string; reviewers_csv: string; as_of?: string }
/** All a visitor has set. It lives in their browser; the server is sent it with each question. */
export interface Plan {
  files: Files | null; scopes: Record<string, number>; rules: Rules; loans: Loan[]; decisions: Record<string, Decision>;
}
export interface Note { text: string; source: "model" | "rules"; label: string; why: string; refused: string[] }

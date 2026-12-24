export type Entry = Record<string, any>;
export interface Manifest { metadata?: Entry; nodes: Record<string, Entry>; sources: Record<string, Entry>; exposures: Record<string, Entry> }

export interface Inputs {
  source: string; column: string; date_column: string; bad_from: string; bad_to: string; today: string; start: string;
  keep_days: number | null; credit_cap: number; dollars_per_credit: number; night_from: string; night_to: string;
  speedup: number; history_days: number;
}
export interface Part { from: string; to: string; start: string; end: string }
export interface Step {
  id: string; model: string; action: "replace_days" | "replace_all" | "rebuild" | "correct" | "by_hand"; loads: string;
  days: number; day_from: string | null; day_to: string | null; bucket: string | null; why: string[]; sql: string[];
  still_wrong: [string, string] | "all" | null; minutes: number; fixed: number; per_day: number; start: string | null; end: string | null;
  parts: Part[]; reads: string[]; timed: boolean; too_long: boolean;
}
export interface Product {
  name: string; label: string; owner: string; tier: number; due: string | null; ready: string | null; late: boolean; stays_wrong: boolean;
  status: "clean" | "ship" | "late" | "pause" | "correct" | "incomplete"; message: string;
}
export interface Plan {
  headline: string; reasons: string[]; warnings: string[];
  advice: { size: string; size_name: string; credits: number; dollars: number; hours: number; rate: number; start: string; end: string; late: number; over_cap: boolean };
  options: { size: string; name: string; credits: number; end: string; late: string[]; over_cap: boolean; chosen: boolean }[];
  starts: { start: string; chosen: boolean; size: string; credits: number; late: string[]; incomplete: string[]; lost_days: number }[];
  steps: Step[]; views: string[]; untouched: { model: string; reads: string[] }[]; products: Product[];
  habits: { plan: string; credits: number; end: string; tables: number }[]; loaded_through: string;
  landing: { oldest_kept: string | null; lost_days: number }; runbook: string;
}
export interface TableResult {
  model: string; rows: number; wrong: number; history_lost: number; duplicates: number; surprises: number;
  example: { row: string; now: string; should: string } | null;
}
export interface Result {
  plan: "bad_days" | "full_refresh" | "repair"; tables: TableResult[]; wrong: number; duplicates: number; history_lost: number;
  sent_changed: number; surprises: number; correction_matches?: boolean | null;
}
export interface Drill {
  failed: { model: string; reason: string; rows_before: number; deleted_before_failure: number; rows_after: number; at: string };
  resumed: boolean; done: string[]; products: { label: string; ship: boolean; waiting_for: string[] }[];
  wrong: number; duplicates: number; surprises: number | null;
}

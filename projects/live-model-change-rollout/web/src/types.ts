export type Route = "nothing" | "in_place" | "rebuild";
export type Decisions = Record<string, string>;
export type Fault = "none" | "kill_database" | "kill_worker" | "lose_row";

export interface Question {
  id: string;
  title: string;
  detail: string;
  samples: { value: string; count: number; plain: string | null }[];
  options: { value: string; label: string; effect: string }[];
  chosen: string | null;
}

export interface Plan {
  route: Route;
  status: "ready" | "decide" | "blocked";
  headline: string;
  changes: { title: string; why: string; route: Route }[];
  questions: Question[];
  blockers: { title: string; fix: string }[];
  naive: { sql: string; effect: string; rows_lost: number }[];
  steps: { key: string; title: string; detail: string; sql: string[]; holds_writes: boolean }[];
}

export interface Entry {
  seq: number;
  step: string;
  state: string;
  note: string;
  data: Record<string, unknown> | null;
  ms: number;
}

export interface Run {
  id: string;
  phase: "running" | "interrupted" | "check_failed" | "failed" | "done" | "abandoned";
  reason: string;
  fault: Fault;
  journal: Entry[];
}

export interface Totals {
  in_table: number;
  set_aside: number;
  rollup: number | null;
  stored: number;
  missing: number;
  doubled: number;
}

export interface LiveState {
  database: { up: boolean; restarts: number };
  table: string;
  version: number;
  source: string;
  sent: number;
  waiting: number;
  totals: Totals;
  rollup: { name: string } | null;
  writes_held: boolean;
  feed_full: boolean;
  feed_error: string | null;
  run: Run | null;
}

export interface SetAside {
  table: string;
  columns: string[];
  rows: (string | number | boolean | null)[][];
}

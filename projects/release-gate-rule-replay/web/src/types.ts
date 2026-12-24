export type TableName = "releases" | "results" | "escapes";
export type Tables = Record<TableName, string>;

export interface Rule {
  failed: boolean;
  reruns: "accept" | "hold" | "excuse";
  flicker_percent: number;
  unproven: boolean;
  scope: "changed" | "all";
  teams_off: string[];
  hold_hours: number;
  sev1_hours: number;
  done: string[];
}

export interface Costs {
  days: number;
  new_test: number;
  stronger_test: number;
  steady_test: number;
  working_env: number;
}

export interface Work { tables: Tables; rule: Rule; costs: Costs }

export type Kind = "clear" | "good_held" | "stopped" | "held_other" | "missed" | "waiting";
export type Advice = "on" | "repair" | "blind" | "off";

export interface ResultRow {
  test: string; flow: string; layer: string;
  result: "passed" | "failed" | "rerun" | "blocked" | "not_run";
  excused: boolean; earlier_runs: number; earlier_reruns: number;
}

export interface Release {
  release: string; team: string; date: string; flows: string[]; kind: Kind; held: boolean; gate_off: boolean;
  reasons: { flow: string; test: string; text: string }[]; rows: ResultRow[]; escapes: string[]; unproven: string[];
}

export interface Escape {
  id: string; release: string; team: string; flow: string; severity: number; hours: number; found: string;
  what: string; stopped: boolean; path: "red" | "rerun" | "not_run" | "no_test" | "green"; why: string;
}

export interface Team {
  team: string; releases: number; escapes: number; stopped: number; holds: number; good_held: number;
  saved: number; cost: number; net: number; advice: Advice; on: boolean;
}

export interface Repair { id: string; kind: string; target: string; teams: string[]; days: number; gain: number; text: string }

export interface Plan {
  base: number; value: number; days: number; days_used: number; chosen: Repair[]; left: Repair[]; not_weighed: number;
  teams_on: string[]; all_teams: string[];
  next_step: { days: number; extra_days: number; value: number; adds: string[]; drops: string[] } | null;
}

export interface Totals {
  stopped: number; escapes: number; sev1_stopped: number; sev1: number; holds: number; good_held: number; good: number;
  releases: number; saved: number; cost: number; net: number; teams_on: number;
}

export interface Answer {
  totals: Totals; teams: Team[]; escapes: Escape[]; releases: Release[]; waiting: Release[]; plan: Plan;
  rule_text: string; note: string;
}

export interface Best {
  rule: Rule; rule_text: string; best: Totals;
  check: { learned_on: number; checked_on: number; from: string; stopped: number; escapes: number; good_held: number; net: number } | null;
}

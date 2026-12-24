export type Stage = "analysis" | "design" | "development" | "evaluation";
export type State = "solo" | "paired" | "hold" | "unproven" | "empty";

export interface Row {
  work_id: string; date: string; group: string; stage: Stage; title: string; status: "done" | "due" | "practice";
  lead_flags: string[] | null; second_flags: string[] | null;
  baseline_days: number | null; signoff_days: number | null; rework_days: number | null;
}
export interface Settings { hours: number; coaching_hours: number; peer_hours: number; catch_bar: number; critical: string[] }
export interface Cell {
  group: string; stage: Stage; state: State; reason: string; next_step: string; reads: number; flaws: number; caught: number;
  catch_rate: number | null; confirm_rate: number | null; missed: Record<string, number>; due: number; open_due: number;
}
export interface Read {
  work_id: string; title: string; group: string; stage: Stage; minutes: number; reader: string; why: string; lead_ready: boolean;
}
export interface Session { group: string; stage: Stage; focus: string; minutes_back: number; why: string }
export interface Board {
  as_of: string | null; groups: string[]; cells: Record<string, Record<Stage, Cell>>;
  speed: Record<string, { pieces: number; at_signoff: number; after_rework: number } | null>;
  plan: {
    used_minutes: number; reading_budget: number; reads: Read[]; peer_reads: Read[]; waiting: Read[]; waiting_minutes: number;
    waiting_without_coaching: number; coaching: Session[]; stop: string[];
  };
  headline: string; trap: string; sponsor: string;
}
export interface Criterion { name: string; looks_for: string; ask: string; stages: Stage[]; critical: boolean }
export interface Sample {
  rows: Row[]; documents: Record<string, string>; settings: Settings; standard: Record<string, Criterion>;
  stages: Record<Stage, string>; minutes: Record<Stage, number>; model: boolean;
  guide: { trap_group: string; trap_stage: Stage; sample_piece: string; recovery_piece: string };
}
export interface Finding { criterion: string; quote: string; why: string; by: string }
export interface Result {
  findings: Finding[]; not_checked: { criterion: string; why: string }[]; discarded: { criterion: string; reason: string }[];
  source: "rules" | "model"; label: string;
}
export interface Outcome {
  work_id: string; lead_flags: string[]; second_flags: string[]; missed: string[]; critical_missed: string[]; false_alarms: string[];
}
export interface Moved { rows: Row[]; board: Board; changes: string[]; outcome?: Outcome }

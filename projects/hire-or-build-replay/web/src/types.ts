export type FactType = "money" | "count" | "flag";
export type Numbers = Record<string, number | string>;

export interface Ask {
  id: string; team: string; role: string; people_asked: number; quote: string; tool_name: string; kind: string;
  rule: string; value: string; facts: Record<string, FactType>; outcomes: string[]; columns: string[]; defaults: Record<string, number>;
}
export interface Example {
  id: number; week: number; message: string; facts: Record<string, number | boolean>; minutes: number;
  tool: string; reason: string; person: string; caught_by: string | null; caught_label: string | null;
}
export interface Part {
  weeks: number; cases: number; acted: number; same: number; different: number; handed_over: number; worst_rate: number | null;
  possible_hours: number; alone_hours: number; approved_hours: number; examples: Example[];
}
export interface Stop { key: string; label: string; why: string; on: boolean; touches: number; catches: number }
export interface Verdict {
  kind: "no_gap" | "hire" | "hire_and_build" | "not_yet" | "bridge" | "build";
  headline: string; reasons: string[]; mode: "alone" | "approved" | null; saved: number; gap_after: number; months: number | null;
  tool_cost: number; hire_cost: number; hire_adds: number; fresh_cases: number | null; fresh_weeks: number | null;
}
export interface Result {
  ask: string; signature: string; opened: string | null; spent: boolean;
  workload: {
    rows: { kind: string; cases_a_week: number; minutes_each: number; hours_a_week: number; share: number }[];
    hours: number; capacity: number; gap: number; cases: number; sql: string;
  };
  weeks: { tuning: number[]; aside: number[] };
  stops: Stop[]; tuning: Part; aside: Part | null; verdict: Verdict; note: string;
}
export interface CaseAnswer {
  reading: { more: boolean; quote: string | null; source: "model" | "rules"; detail: string };
  action: string; reason: string; stop: string | null; more_stop_on: boolean;
}

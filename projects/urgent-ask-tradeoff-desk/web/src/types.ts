export const DISCIPLINES = ["Data", "Applications", "Identity", "Security", "Infrastructure", "Workplace"] as const;
export type Discipline = (typeof DISCIPLINES)[number];
export type Skill = "learning" | "qualified";

export interface Person {
  id: string; name: string; role: string; focus: number;
  skills: Partial<Record<Discipline, Skill>>; out: string[]; oncall: string[];
}
export interface Task {
  id: string; title: string; discipline: Discipline; hours: number; after: string[]; assignee?: string | null;
}
export interface Item {
  id: string; title: string; due: string; fixed: boolean; asked_by: string; why: string;
  state: "committed" | "asked" | "paused"; tasks: Task[];
}
export interface Plan {
  start: string; approval_percent: number; coaching_hours: number; oncall_focus: number;
  partner_rate: number; partner_budget: number; partner_onboarding_days: number;
  people: Person[]; items: Item[];
  freezes: { start: string; end: string; reason: string }[]; holidays: string[];
  pairings: { discipline: Discipline; mentor: string; learner: string }[];
  partners: { item: string; discipline: Discipline }[];
}
export type Move =
  | { kind: "place"; item: string; position: number }
  | { kind: "pause"; item: string }
  | { kind: "coach"; discipline: Discipline; mentor: string; learner: string }
  | { kind: "partner"; item: string; discipline: Discipline };

export interface Row {
  id: string; title: string; due: string; fixed: boolean; state: Item["state"]; ship: string | null;
  status: "held" | "late" | "blocked" | "paused" | "beyond"; late_days: number; why: string[];
}
export interface Week { week: string; used: number; capacity: number; parts: Record<string, number> }
export interface Summary {
  fixed_missed: number; broken: number; days_late: number; paused: number; cost: number; coaching_hours: number;
}
export interface Result { items: Row[]; summary: Summary; load: Record<string, Week[]> }
export interface Evaluation {
  horizon: { start: string; end: string; weeks: number };
  before: Result; asked: Result; trial: Result | null;
  verdict: { tone: "yes" | "no"; headline: string; breaks: string[] };
  sheet: {
    free: number; needed: number; fits: boolean;
    disciplines: { discipline: Discipline; needed: number; free: number; people: number }[];
  } | null;
}
export interface Option {
  moves: Move[]; steps: string[]; summary: Summary; extra_cost: number; extra_coaching: number;
  rescues: { id: string; title: string; from: string | null; to: string | null; because: string }[]; left: string;
}
export interface Options {
  options: Option[]; rejected: { moves: Move[]; steps: string[]; reason: string }[]; tried: number;
}
export interface Coverage {
  people: { id: string; breaks: string[]; fixed: number }[];
  disciplines: { discipline: Discipline; qualified: number; learning: number }[];
}
export interface Decision { plan: Plan; note: string; csv: string; changed: number }
export interface Imported {
  plan: Plan; skipped: { row: number; title: string; reason: string }[]; notes: string[]; finished: number;
}

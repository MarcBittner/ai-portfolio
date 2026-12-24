export type Stage = "attack" | "run" | "grade" | "write";
export interface Evidence { severe_checked: number; missed: number; bar: number; hours_per_case: number }
export interface Build { id: string; name: string; asked_by: string; effort: number; drain: Partial<Record<Stage, number>>; evidence: Evidence | null; [k: string]: unknown }
export interface Engagement { id: string; name: string; scope: number; start: number; due: number; must: boolean; hours: Record<Stage, number>; [k: string]: unknown }
export interface Plan {
  weeks: number;
  pools: Record<Stage, { who: string; hours: number }>;
  engineers: { from_week: number; count: number }[];
  engagements: Engagement[];
  builds: Build[];
}
export interface Report {
  id: string; name: string; domain: string; must: boolean; scope: number; due: number; delivered: number;
  on_time: boolean; finish: number | null; why: string | null; ways_out: { scope: number | null; due: number | null } | null;
}
export interface Trust extends Evidence {
  id: string; name: string; extra: number | null; seen: number | null; upper: number; extra_hours: number | null;
}
export interface Result {
  order: string[]; best: boolean; outcomes: number | null; complete: boolean | null; kept: number; reports: Report[];
  change: { gained: string[]; lost: string[]; more: number } | null;
  this_week: { id: string; name: string; engineers: number }[];
  engineers: number[]; busy: number[];
  builds: { id: string; name: string; crew: number[]; built: number | null; live: number | null; effect: string; why: string }[];
  hold: { id: string; name: string; asked_by: string; effort: number; effect: string; reason: string; put_first: string[] }[];
  steps: { id: Stage; name: string; who: string; waiting: number[]; hours: number[]; used: number[] }[];
  label_hours: number[]; trust: Trust[]; slip: number | null;
}
export interface Lever { id: string; label: string; kept: number; gained: string[]; lost: string[]; more: number; first: string | null }
export interface Count { read: number; severe_checked: number; missed: number; false_alarms: number; missed_ids: string[] }
export interface Note { text: string; by_model: boolean; source: string; checked: string }
export type Mode = "asked" | "best" | "mine";

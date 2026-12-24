export type Kind = "presales" | "implementation" | "expansion" | "product";
export type DateType = "renewal" | "fixed" | "target";
export type OptionKey = "asked" | "best" | "behind";
export type Verdict = "yes" | "yes_if" | "later" | "not_worth" | "no";

export interface Package {
  name: string; skill: string; hours: number; owner?: string | null; started?: boolean; customer_facing?: boolean; after?: string[];
}
export interface Engagement {
  id: string; customer: string; title: string; kind: Kind; date_type: DateType; due: string; notice_days: number;
  miss_cost: number; value: number; utc_offset: number; place: "front" | "date" | "paused"; queue_date: string | null;
  requested_by: string; requested_owner: string; packages: Package[];
}
export interface Engineer {
  name: string; city: string; utc_offset: number; hours: number; out_weeks: number[]; lead: string[]; learning: string[];
}
export interface Rules {
  switch_hours: number; max_parallel: number; handover_hours: number; learning_factor: number; min_overlap: number; test_days: number;
}
export interface Plan { start: string; rules: Rules; engineers: Engineer[]; committed: Engagement[]; asks: Engagement[] }

export interface Row {
  id: string; label: string; customer: string; title: string; kind: Kind; date_type: DateType; due: string; ready_by: string;
  promised: boolean; finish_week: number | null; finish: string | null; windows_late: number; lands_on: string | null;
  slack_weeks: number | null; cost: number; blocked: string[]; why: string;
  packages: { name: string; skill: string; owner: string; hours: number | null; finish_week: number | null }[];
}
export interface Cell { cap: number; out: boolean; switch: number; free: number; parts: { id: string; hours: number }[] }
export interface Schedule {
  engagements: Row[]; engineers: { name: string; city: string; cells: Cell[]; first_free_week: number | null }[];
  mix: Partial<Record<Kind, number>>; broken: number;
}
export interface Slip { id: string; label: string; date_type: DateType; due: string; finish: string | null; lands_on: string | null; why: string; added: number }
export interface Change { kind: string; id: string; text: string }
export interface Option {
  key: OptionKey; on_time: boolean; ask: Row; broken: Slip[]; slipped: Slip[]; thin: string[]; changes: Change[];
  added_cost: number; schedule: Schedule;
}
export interface Answer { id: string; verdict: Verdict; headline: string; options: Option[]; tried: number; reply?: string }
export interface Repair {
  needed: boolean; fixed: boolean; changes: Change[]; added_cost: number; tried: number; plan: Plan;
  still_broken: { id: string; label: string; due: string; lands_on: string | null; why: string; blocked: string[] }[];
}
export interface BestSet {
  take: string[]; value: number; internal_cost: number; combinations: number; complete: boolean; plan: Plan;
  left: { id: string; label: string; headline: string }[];
}
export interface Unlock { already: boolean; complete: boolean; levers: { kind: string; text: string }[] }
export interface Intake {
  source: "model" | "rules"; label: string; notes: string[]; questions: string[];
  basis: { skill: string; quote: string; hours: number; how: string }[];
  draft: Omit<Engagement, "id" | "due" | "miss_cost" | "utc_offset" | "place" | "queue_date"> & { due: string | null };
}

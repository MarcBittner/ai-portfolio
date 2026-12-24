export type Named = { label: string; label_fr: string };
export type Role = Named & { people: number; day_cost: number; whole_project: boolean };
export type Fact = Named & { question: string; question_fr: string; ask_days: number; answers: (Named & { chance: number })[] };
export type Design = Named & { about: string; about_fr: string; not_if: Record<string, number[]> };
export type Task = Named & { role: string; optional: boolean; loses: string; loses_fr: string };
export type Bid = {
  title: string; title_fr: string; about: string; about_fr: string; price: number; deadline_weeks: number; least_margin: number; reserve: number;
  roles: Record<string, Role>; facts: Record<string, Fact>; designs: Record<string, Design>; tasks: Record<string, Task>;
};
export type PlanEdit = {
  design?: string; people?: Record<string, number>; cut?: string[]; price?: number; deadline_weeks?: number;
  known?: Record<string, number>; chances?: Record<string, number[]>;
};
export type Lever = { kind: "design" | "add" | "remove" | "cut" | "price" | "deadline"; target: string; value: number | null;
  holds: number; gain: number; cost: number; weeks: number; possible: number };
export type Question = { fact: string; swing: number; answers: { chance: number; holds: number | null }[] };
export type Verdict = "fixed" | "limits" | "discovery" | "decline";
export type Advice = {
  verdict: Verdict; holds: number; limits: { fact: string; allowed: number[] }[]; limits_broken: number; holds_with_limits: number;
  discovery: { facts: string[]; days: number; sure: number; cost: number } | null;
};
export type Dot = { weeks: number; cost: number; ok: boolean; chance: number; answers: number[] };
export type Case = {
  answers: number[]; likely: boolean; chance: number; ok: boolean; possible: boolean; weeks: number; cost: number;
  waiting: Record<string, number>; tasks: { task: string; role: string; start: number; end: number }[];
};
export type Desk = {
  bid: Bid; plan: { design: string; people: Record<string, number>; cut: string[]; price: number; deadline_weeks: number; known: Record<string, number> };
  shares: Record<string, number[]>; allowed_cost: number; holds: number; on_time: number; on_budget: number; possible: number; overrun: number;
  cases: number; mean_cost: number; mean_weeks: number; advice: Advice; questions: Question[]; levers: Lever[]; dots: Dot[]; case: Case;
  client: string; model: boolean;
};
export type Check = { code: string; ok: boolean; detail: string };
export type Page = { text: string; source: "model" | "rule"; why: string; checks: Check[]; refused: { text: string; checks: Check[] } | null };
export type Sample = { id: string; title: string; title_fr: string; file: string };
export type Lang = "en" | "fr";

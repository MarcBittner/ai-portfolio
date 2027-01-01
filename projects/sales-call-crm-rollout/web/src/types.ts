export type Mode = "auto" | "confirm" | "hand";
export type Swap = { total: number; bill: number; hours: number; over_budget: boolean; new_bill: number };
export type Option = {
  option: string; right: number; wrong: number; missed: number; empty: number; upper: number; proven: boolean;
  mode: Mode; needed: number | null; states: string; swap: Swap;
};
export type FieldPlan = { chosen: string; mode: Mode; pinned: boolean; limit: number; options: Option[] };
export type Month = { bill: number; reading: number; answering: number; hours: number; total: number; unseen_wrong: number; unseen_upper: number; unseen_upper_cost: number; reads: Record<string, number> };
export type Answer = { value: string; quote: string; stopped: string; state: string };
export type Answers = Record<string, Record<string, Answer>>;
export type Plan = Month & {
  fields: Record<string, FieldPlan>; over_budget: boolean; budget: number; calls_month: number; n: number; mixes: number;
  compare: { hand: Month; large: Month }; free: Month & { chosen: Record<string, string> };
  run: { answers: Answers; stopped: number; missing: number; quotes: boolean } | null;
};
export type Call = { id: string; date: string; text: string; truth: Record<string, string> };
export type Sample = {
  fields: Record<string, string>; calls: Call[]; answers: Record<string, Answers>; model: boolean;
  defaults: { settings: Record<string, number>; limits: Record<string, number> };
};
export type Trial = {
  by: "model" | "rules"; note: string;
  fields: Record<string, { value: string; quote: string; by: string; action: "auto" | "confirm" | "ask"; note: string }>;
};

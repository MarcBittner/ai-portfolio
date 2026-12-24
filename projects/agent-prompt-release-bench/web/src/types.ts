export type Step = "read" | "lookup" | "decide" | "reply";
export type Route = "card" | "contracting" | "ask" | "hold";
export type Category = "supplies" | "services" | "construction";
export type Runner = "rules" | "model";
export type Value = string | number | boolean;

export interface Definition {
  read: { total_rule: string; total_unsure: string; newest_only: boolean; words: Record<Category, string>; note: string };
  lookup: { in_force_only: boolean; search_with: string; passages: number };
  decide: { split_days: number };
  reply: { cite_rule: boolean; note: string };
}
export interface Earlier { on: string; vendor: string; amount: number }
export interface Request { unit: string; received: string; email: string; earlier: Earlier[] }
export interface Facts { total: number | null; category: Category | null; vendor: string | null }
export interface Expected extends Facts { route: Route }
export interface Case { id: string; title: string; request: Request; expected: Expected }

export interface Reading extends Facts {
  source?: Runner; model?: string; repaired?: boolean; fallback?: string;
  marks?: Partial<Record<keyof Facts, [number, number]>>;
}
export interface Rule { rule: string | null; limit: number | null; passages: string[] }
export interface Decision { route: Route; why: string; missing: string[]; cite: string | null }
export interface Reply { text: string; source: "template" | "model"; model?: string; repaired?: boolean; fallback?: string }
export interface Outputs { read: Reading; lookup: Rule; decide: Decision; reply: Reply }

export type Status = "ok" | "fault" | "carried" | "lucky" | "given";
export interface StepResult { step: Step; status: Status; wrong: string[]; got: unknown; right: unknown }
export interface Row {
  id: string; steps: StepResult[]; passed: boolean; route: Route; route_right: boolean;
  to_card_wrongly: boolean; first_fault: Step | null; faults: Step[];
}
export interface Replay extends Row { repaired: boolean; remaining: Step[] }
export interface Gate { id: string; ok: boolean; text: string }
export interface Report {
  before: Row[]; after: Row[]; fixed: string[]; broken: string[]; still_failing: string[]; wrongly_to_card: string[];
  passed: number; passed_before: number; count: number; gates: Gate[]; may_publish: boolean; runner: Runner; answered_by: Runner | "mixed";
  changes: { path: string; label: string; old: string; new: string; seen_by: string[] }[];
  evidence: string; prompt: string; prompt_before: string; reply_prompt: string;
}
export interface Option {
  path: string; value: Value; label: string; new: string; passed: number; count: number;
  fixed: string[]; broken: string[]; wrongly_to_card: string[]; may_publish: boolean;
}
export interface Version { number: number; definition: Definition; log: string | null; design: string | null }
export interface Handbook { id: string; title: string; text: string; start: string; end: string | null }
export interface Sample {
  versions: Version[]; draft: Definition; reason: string; cases: Case[]; handbook: Handbook[];
  labels: Record<string, string>; routes: Record<Route, string>;
  values: Record<string, { value: Value; label: string }[]>; model: boolean;
}
export interface Workspace { versions: Version[]; draft: Definition; reason: string; cases: Case[] }

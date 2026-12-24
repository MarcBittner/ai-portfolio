export type Role = "data_engineer" | "ai_engineer" | "analyst" | "privacy";
export type Answer = "yes" | "ask" | "no" | "silent";
export type Status = "start" | "later" | "hold" | "late" | "stop";

export interface Terms {
  purposes: string[] | null;
  train: Answer; outside: Answer; abroad: Answer; link: Answer;
  human_review: boolean | null;
  smallest_cell: number | null;
  ends: string | null;
  notice_days: number | null;
}
export interface Agreement {
  id: string; name: string; owner: string; person_level: boolean; text: string;
  terms: Terms; quotes: Record<string, string>; confirm: string[];
}
export interface Table { id: string; name: string; agreements: string[]; tables: string[]; build_weeks: number }
export interface Work {
  id: string; name: string; purpose: string; uses: { table: string; share_lost: number | null }[];
  method: "train" | "prompt" | "rules"; host: "own" | "vendor_us" | "vendor_abroad";
  human_review: boolean; smallest_cell: number | null; effort: Partial<Record<Role, number>>;
  value_k: number; penalty_k: number; due_week: number; running: boolean; pinned: boolean; changes: string[];
}
export interface Reply { work: string; agreement: string; rule: string; answer: "granted" | "refused" }
export interface Portfolio {
  start: string;
  team: Partial<Record<Role, { people: number; run: number }>>;
  away: { role: Role; from_week: number; to_week: number; people: number; why: string }[];
  agreements: Agreement[]; tables: Table[]; works: Work[]; replies: Reply[];
  assumptions: Record<"own_model_ai_weeks" | "own_model_data_weeks" | "review_analyst_weeks" | "rules_value_lost", number>;
}
export interface Finding {
  rule: string; agreement: string; agreement_name: string; owner: string; level: "stop" | "wait";
  text: string; ask: string; path: string[]; quote: string; weeks: number; refused: boolean;
}
export interface Bar { kind: "wait" | "table" | "build" | "check"; from: number; to: number; label: string }
export interface Decision {
  id: string; name: string; status: Status; label: string; reason: string; worth_k: number; running: boolean;
  pinned: boolean; due_week: number; start_week: number | null; live_week: number | null; earliest_week: number | null;
  swap: { cost_k: number; out: string[]; in: string[] } | null; bars: Bar[]; findings: Finding[];
}
export interface Load {
  role: Role; name: string; listed: number; available: number; planned: number;
  weeks: { free: number; used: number; jobs: { name: string; people: number }[] }[];
}
export interface Change { id: string; name: string; before: Status; after: Status; before_label: string; after_label: string; why: string }
export interface Plan {
  start: string; total_k: number; listed_k: number; chosen: string[]; decisions: Decision[]; load: Load[];
  requests: { agreement: string; name: string; owner: string; answer_week: number; asks: { work: string; work_name: string; rule: string; ask: string }[] }[];
  list_order: { on_time: number; names: string[]; total_k: number; wasted_weeks: number };
  warnings: string[]; complete: boolean; note: string; changes: Change[] | null; portfolio: Portfolio;
}
export interface Way {
  changes: string[]; labels: string[]; work: Work; status: string; live_week: number | null;
  total_k: number; gain_k: number; out: string[]; asks: string[];
}
export interface Reading {
  terms: Terms; quotes: Record<string, string>; confirm: string[]; rejected: string[]; model_says: Partial<Record<keyof Terms, unknown>>; source: string; used_model: boolean;
}
export interface Hire { role: Role; name: string; gain_k: number; proven: boolean; adds: string[]; drops: string[] }

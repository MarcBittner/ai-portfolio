export type Group = { name: string; passed: number; total: number };
export type Setup = { model: string; precision: string; gpu: string | null; context: number; cache: boolean; signed_on: string | null };
export type Result = { model: string; precision: string; context: number; groups: Group[]; guardrail: Group };
export type Traffic = { peak_rps: number; load_factor: number; prompt: number; prompt_p95: number; output: number; prefix: number };
export type Product = {
  id: string; name: string; owner: string; stage: "live" | "launch"; tier: 1 | 2 | 3; data: "customer" | "internal";
  asked: { gpu: string; count: number }; traffic: Traffic; first_word_ms: number; gap_ms: number;
  value_per_week: number; floor_pct: number; setups: Setup[]; results: Result[]; hold?: string | null;
};
export type Model = { id: string; name: string; hosted?: boolean; [k: string]: unknown };
export type Gpu = { id: string; memory_gb: number; nodes: number; per_node: number; rent_usd_hour: number };
export type Review = {
  as_of: string; limits: { review_hours: number; outside_spend: number }; gpus: Gpu[]; models: Model[];
  load_tests: { model: string; precision: string; gpu: string; [k: string]: unknown }[]; policy: unknown; products: Product[];
};
export type Status = "ready" | "sign-off" | "unclear" | "untested" | "worse" | "unfit" | "not allowed" | "wait";
export type PlanRow = { id: string; choice: string; gpus: number; gpu: string | null; status: Status; why: string };
export type Plan = {
  name: string; note: string; gpus: { id: string; used: number; have: number }[]; hours: number; hours_have: number;
  cost: number | null; faults: string[]; rows: PlanRow[]; started: number; launches: number; over: string[]; ok: boolean;
  spend?: number; delay?: number; spend_have?: number;
};
export type Advice = PlanRow & {
  option: string; place: string; held: boolean; action: string; need: number; hours: number; cost: number; blocked: string;
};
export type Check = {
  name: string; before: number; after: number; verdict: "holds" | "worse" | "unclear" | "same"; cases: number;
  change?: number; low?: number; high?: number; margin?: number; more_cases?: number | null;
};
export type SetupRow = {
  index: number; label: string; status: Status; reason: string; hours: number; hosted_cost: number; rent: number;
  gpu: string | null; reference: boolean; checks: Check[];
  size: { gpus: number; steps: string[]; problem: string } | null;
};
export type Answer = {
  fingerprint: string; review: Review; plans: Plan[]; advice: Advice[]; problem: { text: string; cures: string[] } | null;
  released: { id: string; text: string }[]; worth: { limit: string; label: string; worth: number; changes: string[] }[];
  tests_next: { product: string; name: string; setup: number; label: string; reason: string; worth: number }[];
  setups: Record<string, SetupRow[]>;
};
export type Consequence = {
  option: string; setup: number | null; place: string; choice: string; spend: number; hours: number; fits: boolean;
  extra: number | null; others: string[];
};
export type Intake = {
  source: "model" | "rules"; note: string; fields: Record<string, { value: number; quote: string }>;
  dropped: string[]; missing: string[];
};

export type Outcome = "cleared" | "refer" | "hold" | "reject";
export type StepStatus = "pass" | "review" | "hold" | "fail" | "degraded" | "skipped";

export interface Summary {
  id: string;
  name: string;
  tagline: string;
  source: string;
  outcome: Outcome | null;
  human: { outcome: string; reason: string; code_said: string } | null;
  steps: { id: string; status: StepStatus }[];
  reasons: string[];
  tenant: string | null;
}

export interface Check { rule: string; label: string; ok: boolean; detail: string; severity?: string; value?: number | null; limit?: number }
export interface Step { id: string; name: string; status: StepStatus; summary: string; checks: Check[]; ms: number; facts?: Record<string, string | number> }
export interface Hit { owner: string; pct: number; watch_id: string; watch_name: string; list: string; score: number; disposition: { decision: string; reason: string } | null }
export interface MappedLine {
  no: number; page: number; label: string; section: string; values: number[]; account: string | null; method: string; confidence: number;
  status: string; note: string; candidates: [string, number][]; text: string; hint: { account: string; because: string } | null;
}
export interface Suggestion { kind: string; line: number; year: number; label: string; from: number; to: number; why: string }
export interface Finding { rule: string; year: number; printed: number; computed: number; diff: number; account: string; suggestions: Suggestion[]; hint?: string }
export interface Ratio { revenue: number; growth?: number | null; gross_margin?: number; ebitda?: number; net_income?: number; dscr?: number | null; current_ratio?: number | null; leverage?: number | null; debt_to_ebitda?: number | null; total_assets?: number; total_liabilities?: number; total_equity?: number }
export interface Spread { years: number[]; mapped: MappedLine[]; findings: Finding[]; ratios: Record<string, Ratio>; problems: string[]; fixes: Record<string, number> }
export interface Span { step: string; kind: string; ms: number; status: string; attrs: Record<string, unknown> }
export interface Result {
  case_id: string; tenant: string; outcome: Outcome; steps: Step[]; reasons: { step: string; rule: string; text: string; severity: string }[];
  hits: Hit[]; spread: Spread | Record<string, never>; human: Summary["human"]; total_ms: number; why: string; run_id: number; spans: Span[];
}
export interface Fact { id: string; label: string; display: string }
export interface Detail {
  summary: Summary;
  applied: { name: string; address: string; ein_last4: string };
  owners: { name: string; pct: number; kind: string; country: string }[];
  doc: string;
  result: Result;
  spread_sql: { sql: string; ms: number; rows: number; table: Record<string, Record<string, number>> } | null;
  facts: Fact[];
  memo: { source: string; text: string; grounded: boolean; note: string };
  audit: { at: string; actor: string; action: string; detail: string }[];
  deliveries: { delivery: string; event: string; attempt: number; code: number; at: string; note: string }[];
  accounts: Record<string, { id: string; name: string }[]>;
}
export interface Config {
  steps: Record<string, boolean>; min_years: number; min_dscr: number; max_leverage: number; screen_threshold: number; ubo_pct: number; auto_findings: number;
}
export interface Boot {
  tenant: string; tenants: Record<string, { name: string; blurb: string }>; config: Record<string, Config>; steps: Record<string, string>; model: boolean;
  demo_key: string; webhook_secret: string; chaos: Record<string, string>; sink_mode: string; watchlist: number; cases: Summary[];
}
export interface Delivery { delivery: string; case_id: string; event: string; status: string; body: string; attempts: { attempt: number; code: number; sig_ok: number; backoff_s: number; at: string; note: string }[] }

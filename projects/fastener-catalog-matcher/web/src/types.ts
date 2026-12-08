export type Cls = "matched" | "ambiguous" | "no_match" | "refuse";

export interface Candidate { id: string; label: string; price: number; stock: number; grade: string; finish: string }
export interface Suggestion {
  status: "suggested" | "dropped" | "none" | "unavailable";
  sku?: string; reason?: string; tier?: string; label?: string; raw?: string; dropped_ids?: string[]; message?: string;
}
export interface Row {
  id: string; text: string; class: Cls; spec: Record<string, string | number | null> | null;
  sku: string | null; effective_sku: string | null; effective_label: string | null;
  candidates: Candidate[]; confidence: number | null; review: boolean; explain: string; guard: string | null;
  qty: number | null; unit_price: number | null; line_total: number | null; discount_pct: number | null;
  stock_note: string | null; override: { sku: string; by: string; reason: string } | null; suggestion: Suggestion | null;
}
export interface Verification { ok: boolean; drift: { stated: string; nearest: string; code_value: number }[]; dropped_ids: string[] }
export interface Narration {
  text: string; source: "model" | "template"; tier: string | null; label: string; overridden: boolean;
  verification: Verification; model_text: string | null;
}
export interface Analysis {
  rows: Row[]; counts: Record<Cls, number>; model_used: boolean;
  quote: { lines: number; priced: number; pending: number; total: number; narration: Narration };
}
export interface Scenario { title: string; text: string }
export interface Config { llm_available: boolean; scenarios: Record<string, Scenario>; skus: { id: string; label: string }[] }
export interface EvalReport {
  cases: number; passed: boolean; metrics: Record<string, number>; gate: Record<string, number>;
  per_class: { class: string; cases: number; precision: number | null; recall: number | null }[];
  drift: { bad_probes: number; caught: number; clean_probes: number; false_alarms: number };
  limits: { cases: number; sent_to_review: number; wrong_sku: number };
  misses: { text: string; expected: string; got: string }[];
}
export interface AuditEntry { ts: number; action: string; detail: Record<string, unknown>; hash: string }
export interface Audit { entries: AuditEntry[]; chain_ok: boolean }

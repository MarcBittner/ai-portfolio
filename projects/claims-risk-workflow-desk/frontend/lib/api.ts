export type Band = "low" | "elevated" | "high";

export interface ClaimSummary {
  id: string;
  claimant: string;
  line: string;
  injury: string;
  projected_medical: number;
  score: number;
  band: Band;
  action: string;
  action_label: string;
  has_signals: boolean;
  reviewed: boolean;
}

export interface Driver {
  code: string;
  label: string;
  points: number;
  source: "structured" | "ai" | "rules" | string;
  evidence: string;
}

export interface Risk {
  score: number;
  raw_points: number;
  band: Band;
  action: string;
  action_label: string;
  drivers: Driver[];
}

export interface Signal {
  code: string;
  quote: string;
  source: string;
}

export interface RejectedSignal {
  code: string;
  quote: string;
  reason: string;
}

export interface Extraction {
  claim_id: string;
  note_redacted: string;
  risk_before: Risk;
  risk_after: Risk;
  accepted: Signal[];
  rejected: RejectedSignal[];
  mode_used: string;
  tier: string;
  tier_label: string;
  model_note?: string;
}

export interface Decision {
  claim_id: string;
  decision: string;
  action: string;
  action_label: string;
  reviewer: string;
  note: string;
  at: string;
}

export interface ClaimDetail {
  id: string;
  claimant: string;
  line: string;
  state: string;
  reported_at: string;
  injury: string;
  injury_class: string;
  medical_billed: number;
  projected_medical: number;
  weekly_wage: number;
  lost_days: number;
  expected_lost_days: number;
  attorney_represented: boolean;
  surgery_recommended: boolean;
  prior_claims: number;
  treatment_gap_days: number;
  comorbidities: string[];
  note_redacted: string;
  risk_baseline: Risk;
  risk: Risk;
  extraction: Extraction | null;
  decision: Decision | null;
}

export interface Stage {
  name: string;
  status: string;
  detail: string;
  started_ms: number | null;
  finished_ms: number | null;
}

export interface JobEvent {
  seq: number;
  offset_ms: number;
  type: string;
  message: string;
  claim_id?: string;
}

export interface JobItem {
  claim_id: string;
  claimant: string;
  score: number;
  band: Band;
  action: string;
  action_label: string;
  signals: string[];
}

export interface DeadLetter {
  claim_id: string;
  reason: string;
}

export interface OutboxEvent {
  type: string;
  claim_id: string;
  payload: { score: number; band: Band; action: string };
}

export interface Job {
  id: string;
  idempotency_key: string;
  feed: string;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  stages: Stage[];
  events: JobEvent[];
  items: JobItem[];
  dead_letters: DeadLetter[];
  outbox: OutboxEvent[];
}

export interface QueueRow {
  claim_id: string;
  claimant: string;
  score: number;
  band: Band;
  action: string;
  action_label: string;
  decision: string;
  reviewer: string;
}

export interface AuditEntry {
  seq: number;
  at: string;
  kind: string;
  detail: Record<string, unknown>;
}

export interface EvalCheck {
  name: string;
  ok: boolean;
  detail: string;
}

export interface EvalReport {
  checks: EvalCheck[];
  passed: number;
  failed: number;
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    cache: "no-store",
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error((body as { error?: string }).error ?? `HTTP ${response.status}`);
  }
  return body as T;
}

export function post<T>(path: string, payload: unknown): Promise<T> {
  return api<T>(path, { method: "POST", body: JSON.stringify(payload) });
}

export async function postWithStatus<T>(path: string, payload: unknown): Promise<{ status: number; body: T }> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = (await response.json().catch(() => ({}))) as T;
  if (!response.ok) {
    throw new Error((body as { error?: string }).error ?? `HTTP ${response.status}`);
  }
  return { status: response.status, body };
}

export function money(value: number): string {
  return `$${value.toLocaleString("en-US")}`;
}

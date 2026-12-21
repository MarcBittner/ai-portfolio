export interface CoverageRow {
  matter_type: string;
  label: string;
  coverage_percent: number;
  waiting_days: number;
  requires_approval: boolean;
  line: string;
}

export interface Member {
  employee_id: string;
  name: string;
  plan_code: string;
  plan_name: string;
  employer_group: string;
  group_code: string;
  status: string;
  coverage_start: string;
  state: string;
  last_feed_event: string;
  coverages: CoverageRow[];
}

export interface Meta {
  members: Member[];
  matter_types: { code: string; label: string }[];
  systems: { system: string; role: string }[];
  connector_ok: boolean;
  service: string;
  api_version: string;
}

export interface EligibilityResult {
  member_id: string;
  matter_type: string;
  matter_label: string;
  eligible: boolean;
  reasons: string[];
  coverage_percent: number;
  waiting_days: number;
  days_enrolled: number;
  feed: Record<string, unknown>;
  feed_error: string;
  request_id: string;
}

export interface TraceEvent {
  id: number;
  matter_code: string;
  request_id: string;
  service: string;
  endpoint: string;
  attempt: number;
  status_code: number;
  latency_ms: number;
  outcome: string;
  detail: string;
  created_at: string;
}

export interface Matter {
  code: string;
  member_id: string;
  member_name: string;
  plan_name: string;
  matter_type: string;
  matter_label: string;
  description: string;
  status: string;
  coverage_percent: number | null;
  reasons: string[];
  failed_step: string;
  error_detail: string;
  attorney: string;
  law_firm: string;
  slot: string;
  booking_ref: string;
  packet_id: string;
  documents: string[];
  gross_fee: string;
  plan_pays: string;
  member_due: string;
  billing_entry_id: string;
  notification_id: string;
  request_id: string;
  created_at: string;
  trace: TraceEvent[];
}

export interface WebhookResult {
  status: string;
  event_id: string;
  summary?: string;
  note?: string;
  error?: string;
}

export interface WebhookRow {
  event_id: string;
  event_type: string;
  employee_id: string;
  signature_valid: boolean;
  processed: boolean;
  summary: string;
  received_at: string;
}

export interface ModelAnswer {
  text: string;
  tier: string;
  label: string;
  cached: boolean;
}

export interface AssistResult {
  member_id: string;
  question: string;
  display_answer: string;
  answer_source: string;
  rules_answer: string;
  model: ModelAnswer | null;
  model_status: string;
  guardrail: { flagged: boolean; unsupported: string[]; note: string };
  facts: string[];
}

export interface StandardCheck {
  name: string;
  status: string;
  detail: string;
}

export interface StandardsResult {
  checks: StandardCheck[];
  build: { python: string; django: string; tests_passed: number | null; ruff: string; built_at: string };
  api_version: string;
  docs: Record<string, string>;
}

export interface EnrollmentWindowRow {
  group_code: string;
  group_name: string;
  state: "open" | "upcoming" | "closed" | "none";
  opens_on: string;
  closes_on: string;
  days_left: number;
}

export interface ElectionRow {
  id: number;
  employee_id: string;
  from_plan: string;
  to_plan: string;
  monthly_premium: string;
  payroll_entry_id: string;
  effective_on: string;
  created_at: string;
}

export interface EnrollmentOverview {
  today: string;
  windows: EnrollmentWindowRow[];
  plans: { code: string; name: string; monthly_premium: string }[];
  elections: ElectionRow[];
}

export interface ElectionResult {
  employee_id: string;
  plan_code: string;
  request_id: string;
  accepted: boolean;
  reasons: string[];
  election: ElectionRow | null;
}

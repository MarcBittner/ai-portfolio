export type Bucket = "deadline" | "workable" | "negative" | "not_workable" | "expired";

export type Finding = {
  code: string;
  severity: "error" | "warning";
  field: string;
  message: string;
  fix_class: string;
};

export type Row = {
  id: number;
  claim_number: string;
  patient: string;
  payer: string;
  claim_type: string;
  carc: string;
  rarc: string;
  reason: string;
  cpt: string;
  allowed_cents: number;
  denial_date: string;
  days_left: number;
  bucket: Bucket;
  bucket_reason: string;
  overturn_rate: number;
  appeals_worked: number;
  appeals_overturned: number;
  minutes: number;
  fix_class: string;
  fix_label: string;
  expected_cents: number;
  yield_cents_per_hour: number;
  errors: number;
  warnings: number;
  first_error: string;
  edit_classes: string[];
  fix_matches_edits: boolean;
  needs_person: boolean;
  in_plan: boolean;
};

export type Plan = {
  claim_ids: number[];
  claims_selected: number;
  minutes_used: number;
  minutes_idle: number;
  next_claim_minutes: number;
  expected_cents: number;
  left_cents: number;
  left_claims: number;
  expiring_unworked_claims: number;
  expiring_unworked_cents: number;
  advice: string;
};

export type Batch = {
  payer_id: number;
  carc: string;
  rarc: string;
  payer: string;
  reason: string;
  fix_class: string;
  fix_label: string;
  source: string;
  claims: number;
  minutes: number;
  expected_cents: number;
  blocked: number;
};

export type Board = {
  today: string;
  hours: number;
  rate_cents: number;
  q: string;
  open_claims: number;
  shown: number;
  rows: Row[];
  buckets: Record<string, { claims: number; allowed_cents: number; expected_cents: number }>;
  plan: Plan;
  batches: Batch[];
  closed: Record<string, { claims: number; allowed_cents: number }>;
  deadline_days: number;
};

export type Coverage = {
  id: number;
  payer_id: number;
  payer_name: string;
  member_id: string;
  subscriber_name: string;
  subscriber_dob: string;
  relationship: string;
  active_from: string;
  active_to: string | null;
  verified_on: string | null;
};

export type Line = {
  position: number;
  cpt: string;
  modifiers: string[];
  units: number;
  pos: string;
  dx_pointers: number[];
  charge_cents: number;
  description: string;
  mue_limit: number | null;
  allowed_modifiers: string[];
  allowed_pos: string[];
};

export type Detail = {
  id: number;
  claim_number: string;
  claim_type: string;
  status: string;
  status_note: string;
  patient: { name: string; dob: string; id: number };
  payer: string;
  payer_id: number;
  provider: { name: string; directory_npi: string | null };
  dos: string;
  denial_date: string;
  billed_cents: number;
  allowed_cents: number;
  carc: string;
  rarc: string;
  remark: string;
  reason: string;
  reason_key: string;
  rendering_npi: string;
  prior_auth: string;
  coverage: Coverage | null;
  lines: Line[];
  diagnoses: { position: number; code: string }[];
  findings: Finding[];
  blocking: number;
  score: Row;
  fix_label: string;
  coverages: Coverage[];
  audit: { at: string; action: string; detail: string }[];
};

export type Triage = {
  source: string;
  accepted: boolean;
  checked: string;
  fix_class: string;
  fix_label: string;
  field: string;
  why: string;
};

export type BatchResult = {
  fix_label: string;
  reason_key: string;
  applied: { claim_number: string; patient: string; id: number }[];
  held: { claim_number: string; patient: string; code: string; message: string; id: number }[];
  applied_count: number;
  held_count: number;
  replayed: boolean;
  idempotency_key: string;
};

export type Checked = {
  findings: Finding[];
  blocking: number;
  score: Row;
  reason: string;
  reason_key: string;
  fix_label: string;
  rank: number;
  of: number;
  hours: number;
};

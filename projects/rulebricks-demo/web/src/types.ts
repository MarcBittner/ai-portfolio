export interface Order {
  tier: string;
  total: number;
  region: string;
  promo: string;
}

export interface Row {
  id: string;
  n: number;
  name: string;
  tier: string[];
  region: string[];
  promo: string[];
  total_min: number;
  total_max: number | null;
  discount: number;
  approval: boolean;
  expr: string;
}

export interface Outcome {
  discount_pct: number;
  approval_required: boolean;
  matched_row: string | null;
  matched_n: number | null;
}

export interface VersionMeta {
  n: number;
  status: string;
  note: string;
  author: string;
  date: string;
  rows: number;
}

export interface Check {
  overlaps: { rows: number[]; cells: number }[];
  gaps: { cells: number; example: Order | null };
  clean: boolean;
  issue_cells: number;
}

export interface CaseResult {
  id: string;
  name: string;
  input: Order;
  expected: { discount_pct: number; approval_required: boolean };
  got: Outcome;
  ok: boolean;
  row_n: number | null;
  row_name: string | null;
}

export interface FieldChange {
  before: unknown;
  after: unknown;
}

export interface Diff {
  changed: { id: string; n: number; name: string; fields: Record<string, FieldChange> }[];
  added: { id: string; n: number; name: string }[];
  removed: { id: string; n: number; name: string }[];
}

export interface AppState {
  company: string;
  domains: { tier: string[]; region: string[]; promo: string[] };
  versions: VersionMeta[];
  draft: number;
  live: number;
  rows: Row[];
  check: Check;
  cases: CaseResult[];
  orders: number;
  diff: Diff;
  sample: Order;
}

export interface EvalResult {
  version: number;
  outcome: Outcome;
  trace: { n: number; id: string; hit: boolean }[];
  eval_ms: number;
}

export interface Flip extends Order {
  id: string;
  before: Outcome;
  after: Outcome;
  delta: number;
}

export interface BacktestResult {
  base: number;
  candidate: number;
  orders: number;
  flipped: number;
  base_revenue: number;
  candidate_revenue: number;
  revenue_delta: number;
  flipped_orders: Flip[];
  by_row: { row: string; n: number | null; count: number; delta: number }[];
  eval_ms: number;
  diff: Diff;
}

export interface Proposal {
  tier: string[];
  region: string[];
  promo: string[];
  total_min: number;
  total_max: number | null;
  discount: number;
  approval: boolean | null;
}

export interface Verdict {
  ok: boolean;
  kind: string;
  message: string;
  overlap_rows?: number[];
  replaces_rows?: number[];
  rows_after?: number;
}

export interface AskResult {
  parser: string;
  error?: string;
  proposal?: Proposal;
  verdict?: Verdict;
  expr_preview?: string;
}

export interface PublishBlock {
  message: string;
  failing: CaseResult[];
}

export interface Published {
  published: number;
  endpoint: string;
  next_draft: number;
  cases_passed: number;
}

export interface CallResult extends Outcome {
  version: number;
  eval_ms: number;
}

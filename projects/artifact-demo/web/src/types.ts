export interface Pin {
  ref: string;
  pin: string;
  function: string;
}
export interface Part {
  value: string;
  footprint: string;
  fields: Record<string, string>;
}
export interface Design {
  parts: Record<string, Part>;
  nets: Record<string, Pin[]>;
}
export interface Layout {
  width: number;
  height: number;
  parts: Record<string, [number, number]>;
  buses: Record<string, number>;
  new_part_offset: [number, number];
}
export interface Finding {
  id: string;
  rule: string;
  ref: string;
  net: string;
  severity: string;
  title: string;
  detail: string;
  measured: Record<string, number>;
}
export interface DiffLine {
  kind: "added" | "removed" | "changed";
  ref: string;
  detail: string;
}
export interface Ghost {
  design: Design;
  diff: DiffLine[];
  positions: Record<string, [number, number]>;
  added: string[];
  changed: string[];
}
export interface Proposal {
  id: string;
  finding_id: string;
  rule: string;
  status: "pending" | "approved" | "rejected" | "stale";
  source: "rules" | "model";
  label: string;
  change: Record<string, string> | null;
  reason: string;
  verified: boolean;
  check: string;
  note: string | null;
  reviewer: string | null;
  ghost: Ghost | null;
}
export interface Checkpoint {
  id: string;
  name: string;
  reviewer: string | null;
  finding_id: string | null;
  diff: DiffLine[];
  at: string;
  findings_open: number;
}
export interface Reviewer {
  name: string;
  role: string;
}
export interface RuleInfo {
  rule: string;
  title: string;
  kind: string;
  reviewer: Reviewer;
  open: number;
}
export interface BomRow {
  ref: string;
  value: string;
  footprint: string;
  fields: string;
}
export interface State {
  design: Design;
  layout: Layout;
  findings: Finding[];
  rules: RuleInfo[];
  proposals: Proposal[];
  checkpoints: Checkpoint[];
  bom: { gate: "blocked" | "open"; open_findings: number; rows: BomRow[] };
  reviewers: Reviewer[];
  model_available: boolean;
}
export interface RuleResult {
  rule: string;
  title: string;
  before: number;
  after: number;
  status: "pass" | "fail";
  changed: boolean;
}
export interface Recheck {
  rules: RuleResult[];
  target_cleared: boolean;
  new_findings: string[];
  remaining: number;
  passed: boolean;
}

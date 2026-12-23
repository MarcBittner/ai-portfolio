export type Scorecard = {
  level: "Department" | "Pod" | "Adjuster"; name: string; tier: number; open_files: number; past_timer: number;
  audit_45_pct: number | null; submitted_30_pct: number | null; avg_days_to_submit: number | null;
  collected_pct: number | null; claimed: number; collected: number;
};
export type FileRow = {
  id: number; ref: string; insured: string; peril: string; adjuster: string; pod: string; stage: number;
  stage_name: string; age_days: number; stage_days: number; sla_days: number; overdue: boolean; passed: number; total: number;
};
export type Stage = { position: number; name: string; owner_role: string; sla_days: number; exit_item: string | null; trigger_note: string };
export type Check = { check_key: string; label: string; passed: boolean; evidence: string };
export type ClaimFile = FileRow & {
  checks: Check[]; items: string[]; stages: Stage[];
  log: { kind: string; at: string; note: string }[];
  findings: { check_key: string; outcome: string }[];
};
export type Board = {
  scorecards: Scorecard[]; files: FileRow[];
  backlog: { outcome: string; check_key: string; files: number; refs: string }[];
};
export type Answer = { text: string; source: string; checked: string; cited: { id: string; title: string }[] };

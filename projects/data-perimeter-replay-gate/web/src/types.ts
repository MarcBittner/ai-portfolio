export type Status = "refused" | "unknown" | "accepted";
export interface Trace { operator: string; key: string; wanted: string[]; logged: string; result: boolean | null }
export interface Group {
  id: string; status: Status; caller: string; name: string; listed: boolean; owner: string | null; data: string | null;
  on_failure: "silent" | "pages" | "unlisted"; impact: string | null; calls: number; actions: string[]; networks: string[];
  last: string; gap_hours: number | null; why: string; node: string | null; policy: string | null; sid: string | null;
  trace: Trace[]; example: unknown; note: string;
}
export interface Case { name: string; why: string; bad: boolean; unknown: boolean; stopped_by: string }
export interface Result {
  go: boolean; holds: string[]; groups: Group[]; theft: Case[]; must_work: Case[];
  gaps: { name: string; owner: string; every_hours: number }[];
  counts: { in_window: number; judged: number; exempt: number; already_failing: number; refused: number; unknown: number };
  size: number; window: [string, string] | null; disagree: number;
}
export interface Repair {
  kind: string; label: string; detail: string; policy: string; safe: boolean; wide: boolean;
  opens: string[]; breaks: string[]; fixes: string[];
}
export interface Step { for: string; label: string; detail: string }
export interface Acceptance { caller: string; actions: string[]; by: string; reason: string }
export interface Target { id: string; name: string; kind: string }
export interface Sample { policy: string; policy_name: string; org: string; targets: Target[]; records: number }
export interface Ask {
  policy: string; policy_name: string; target: string; days: number; accepted: Acceptance[]; org?: string; log?: string;
}

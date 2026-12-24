export type Files = Record<string, string>;
export type Kind = "breach" | "missing" | "ok";
export interface Cause { id: string; title: string; why: string }
export interface Cell { breach: number; missing: number; allowed: number; seen: number; walled: boolean; docs: string[] }
export interface Workspace { id: string; name: string; docs: number; in_scope: boolean; walls: string[] }
export interface Finding {
  kind: Kind; causes: Cause[]; pairs: number; people: number; docs: number; workspaces: string[];
  example: { person: string; doc: string };
}
export interface Step {
  fix: string; title: string; owner: string; does: string; breach: number; missing: number;
  now: { breach: number; missing: number } | null;
}
export interface Report {
  verdict: { state: "go" | "part" | "hold"; title: string; reason: string; hold?: string[] };
  gates: { id: string; label: string; ok: boolean; detail: string }[];
  totals: { breach: number; missing: number; allowed: number; missing_pct: number; people: number; docs: number };
  people: { id: string; name: string }[];
  workspaces: Workspace[];
  cells: Record<string, Cell>;
  findings: Finding[];
  plan: Step[];
  holds: string[];
  names: Record<string, string>;
  notes: string[];
}
export interface Change { file: string; lines: string[]; more: number }
export interface Trace {
  person: string; name: string; doc: string; doc_name: string; workspace: string; workspace_name: string; kind: Kind;
  causes: Cause[];
  steps: { step: string; ok: boolean; dms: string; library: string; rows: [string, string][] }[];
}
export interface Ticket {
  title: string; body: string; source: "rules" | "model"; label: string; checked: string;
  owner: string; key: { ticket: string; firm: string }[]; rows_before: number; rows_after: number; person: string; doc: string; files: Files;
}
export interface Sample { id: string; name: string; stage: string; files: Files }
export interface Limits { missing_pct: number; wall_hours: number }

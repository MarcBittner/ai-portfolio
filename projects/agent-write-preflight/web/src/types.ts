export type Skipped = {
  field: string; label: string; form: "mandatory" | "read-only"; rule: string; kind: string; when: string;
  condition: string; agent?: string; server?: string; notes?: string[]; view: string;
};
export type Effect = { kind: string; words: string; rule: string; script: string; line: number | null; code: string; chain: string[] };
export type Unread = { what: string; why: string; rule: string; script: string; line: number | null; code: string; blocking: boolean };
export type Limit = { label: string; property: string; values: string[]; labels: string[] };
export type ToolRow = {
  name: string; description: string; table: string; operation: string; verdict: string; why: string;
  skipped: Skipped[]; covered: Skipped[]; limits: Limit[]; effects: Effect[]; unread: Unread[]; sets_off: string[];
  definition: unknown; gate: unknown;
};
export type DataPolicy = { table: string; short_description: string; conditions: string; tools: string[]; note?: string;
  fields: { field: string; mandatory: boolean; read_only: boolean }[] };
export type Report = {
  headline: string; tools: ToolRow[]; unread: { what: string; why: string }[]; ignored: { what: string; count: number }[];
  access: { table: string; field: string; operation: string; scripted: boolean; through: string[] }[]; roles: string[];
  files: { tools: unknown; gate: unknown; data_policies: DataPolicy[] };
  measured: { records: number; scripts: number; understood: number; share: number; ms: number };
};
export type Refused = { field?: string; input?: string; label?: string; rule?: string; allowed?: string | string[] };
export type Result = { ok: boolean; error?: string; message?: string; detail?: string; next?: string; fields?: Refused[];
  unchanged?: boolean; record?: Record<string, string> };
export type Step = { type: "say" | "call" | "result"; who: string; text?: string; tool?: string;
  arguments?: Record<string, unknown>; result?: Result };
export type Approval = { id: string; tool: string; summary: string; status: string; note: string; people: number };
export type Comparison = {
  rows: { kind: string; what: string; predicted: number; at_most: number; happened: number }[];
  surprises: { kind: string; rule: string }[]; excused: { kind: string; rule: string }[]; not_seen: string[];
  unread: Unread[]; errors: { rule: string; message: string }[];
  changed: { kind: string; label: string; title: string; rule: string }[]; ms: number; reads: number;
};
export type State = {
  sandbox: string; mcp: string; now: string; comparison: Comparison | null; approvals: Approval[];
  outbox: { id: number; kind: string; name: string; people: string[]; subject: string; rule: string }[];
  children: { open: number; all: number };
  run: null | { tool: string; task: string; gated: boolean; steps: Step[]; status: string; acting: { kind: string; label: string } };
};
export type Info = {
  acting: { kind: string; label: string }; limits: { update_set_mb: number; tools_mb: number };
  reads: { records: string[]; scripts: string[]; operators: string[]; ignores: string[] };
};

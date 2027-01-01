export type Want = "open" | "closed";
export type Verdict = "works" | "shut" | "breaks" | "opens" | "missing" | "broken" | "stays_open" | "unsure";

export interface PathSpec {
  id?: string;
  name: string;
  from: string[];
  to: string;
  port: number;
  want: Want;
  new: boolean;
  impact: string;
  owner: string;
}

export interface Hop {
  text: string;
  cloud: string;
  at: string;
  ok: boolean | null;
  by: string[];
}

export interface Leg {
  hops: Hop[];
  arrived: boolean;
}

export interface Answer {
  state: "open" | "closed" | "partly" | "unknown" | "absent";
  text: string;
  tried: number;
  starts: number;
  failing_names: string[];
  trace: null | {
    source: string;
    target: string | null;
    subnet: string;
    name: Leg | null;
    request: Leg | null;
    reply: Leg | null;
  };
}

export interface PathRow extends PathSpec {
  id: string;
  verdict: Verdict;
  today: Answer;
  after: Answer;
  causes: string[];
}

export type Change = { hold: true } | { type: string; values: Record<string, unknown> };
export type Changes = Record<string, Change>;

export interface Edit {
  address: string;
  title: string;
  why: string;
  path: string;
  code: string;
  others: { title: string; why: string; changes: Changes }[];
}

export interface Report {
  counts: { create: number; update: number; delete: number; replace: number };
  other_changes: number;
  decision: "go" | "stop" | "look" | "no_paths";
  terraform_version: string;
  paths: PathRow[];
  findings: { level: "refused" | "risk"; text: string; by: string[] }[];
  unlisted: { from: string; to: string; from_name: string; to_name: string; ports: number[]; today: string; after: string; why: string }[];
  scan_note: string;
  not_read: { address: string; type: string; action: string }[];
  changes: { address: string; action: string; type: string; held: boolean; edited: boolean; values: Record<string, unknown> | null }[];
  extra: { address: string; type: string; new: boolean }[];
  places: string[];
  ways: {
    planned: { good: number; total: number };
    safe: null | { found: boolean; held: string[]; lost: string[]; changes: Changes; good: number; total: number };
    repair: null | { found: boolean; edits: Edit[]; left: string[]; changes: Changes; gave_up: boolean; good: number; total: number };
  };
}

export interface Reads {
  types: string[];
  keys: string[];
  not_followed: string;
}

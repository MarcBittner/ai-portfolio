export type Verdict = "ok" | "signed" | "false" | "hold" | "check" | "none";
export type Status = "current" | "work" | "ready" | "approved" | "reopened";

export interface Version {
  label: string;
  approved_on: string;
  files: Record<string, string>;
  notice: string;
}

export interface GuideText {
  id: string;
  title: string;
  text: string;
  original: string;
}

export interface Work {
  versions: Version[];
  documents: GuideText[];
  as_of: string;
  standard: number;
  rulings: string[];
  signoffs: Record<string, string>;
  approvals: Record<string, { text_hash: string; version: string }>;
}

export interface Excerpt {
  version: string;
  path: string;
  line: number;
  from: number;
  lines: string[];
}

export interface Claim {
  kind: string;
  verdict: Verdict;
  text: string;
  reason: string;
  since: string | null;
  fact_id: string;
  before: Excerpt | null;
  after: Excerpt | null;
}

export interface Sentence {
  text: string;
  start: number;
  end: number;
  key: string;
  verdict: Verdict;
  claims: Claim[];
  suggestion: string | null;
  note: string | null;
}

export interface Block {
  kind: "heading" | "step" | "bullet" | "text";
  level: number;
  marker: string;
  sentences: Sentence[];
}

export interface Change {
  id: string;
  kind: string;
  group: string;
  title: string;
  sentence: string;
  since: string;
  announced: boolean;
  held: boolean;
  before: Excerpt | null;
  after: Excerpt | null;
  sentences: number;
  missing_in: string[];
}

export interface Gap extends Change {
  key: string;
  note: string | null;
  blocks: boolean;
  why: string;
  suggestion: string | null;
  result_text: string | null;
}

export interface Guide {
  id: string;
  title: string;
  blocks: Block[];
  gaps: Gap[];
  tally: Record<"ok" | "signed" | "false" | "hold" | "check", number>;
  total: number;
  accuracy: number | null;
  blockers: { kind: string; text: string }[];
  stale: string[];
  status: Status;
  text_hash: string;
  approved_version: string | null;
  due: string | null;
  days_left: number | null;
}

export interface Conflict {
  fact_id: string;
  ruled: boolean;
  title: string;
  question: string;
  screen: Excerpt | null;
  flow: Excerpt | null;
}

export interface Result {
  documents: Guide[];
  changes: Change[];
  ignored: string[];
  conflicts: Conflict[];
  notices: string[];
  clocks: { label: string; approved_on: string; due: string; skipped: string[] }[];
  live: string;
  first: string;
}

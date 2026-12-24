export interface Exchange {
  method: string;
  path: string;
  headers?: Record<string, string>;
  body?: string;
  status: number;
  etag?: string;
  answer?: string;
}

export interface Step {
  n: number;
  who: string;
  call: string;
  summary: string;
  with?: string[];
  mail?: Exchange;
  exchange: Exchange;
  together?: boolean;
}

export interface Look {
  subject: string;
  read: Exchange;
  events: Exchange;
}

export interface Finding {
  n: number;
  rule: { id: string; rule: string; suggested?: boolean };
  text: string;
  steps: Step[];
  judge: Look[];
  race?: { broke: number; tries: number };
  replays: { broke: boolean; tries: number }[];
  found_ms: number;
  ways: string[];
  go_test: string;
  curl: string;
}

export interface Recheck {
  broke: number;
  tries: number;
  valid: boolean;
  why?: string;
  steps: Step[];
}

export interface Everyday {
  name: string;
  works: boolean;
  why?: string;
  steps: Step[];
}

export interface RandomRun {
  calls: number;
  sequences: number;
  ms: number;
  broken: { rule: string; text: string; after_calls: number; after_ms: number }[];
}

export interface Coverage {
  pairs: number;
  pairs_tried: number;
  pairs_not_tried: string[];
  calls_that_never_succeeded: string[];
  calls_without_a_rule: string[];
  pairs_at_once_not_sent: number;
  every_state_up_to_max_length_seen: boolean;
  max_length: number;
  states: number;
  grid: { call: string; who: string; tried: number; accepted: boolean }[];
}

export interface Done {
  verdict: string;
  budget_ms: number;
  rules_hash: string;
  search: {
    calls: number;
    sequences: number;
    ms: number;
    calls_without_an_answer: number;
    coverage: Coverage;
    races: { calls: string; broke: number; tries: number }[];
    seen_not_proved: { rule: string; text: string; why: string }[];
    breaks_of_suggested_rules: Finding[];
    model?: { name: string; suggested: number; refused: number; proved: number };
  };
}

export interface FixResult {
  holds: boolean;
  proof_gone: boolean;
  rule_clean: boolean;
  everyday_ok: boolean;
  nothing_new: boolean;
  still_open: string[];
  new: string[];
  proof_record: string;
}

export interface Planted {
  hole: string;
  title: string;
  found: boolean;
  ms: number;
}

export interface Progress {
  calls: number;
  sequences: number;
  per_second: number;
  ms: number;
  length: number;
  now?: { who: string; call: string; status: number }[] | null;
}

export type Event =
  | { type: "phase"; data: string }
  | { type: "finding"; data: Finding }
  | { type: "way"; data: { n: number; way: string } }
  | { type: "unproved"; data: { rule: string; text: string; why: string } }
  | { type: "random"; data: RandomRun }
  | { type: "everyday"; data: Everyday[] }
  | { type: "planted"; data: Planted[] }
  | { type: "proof"; data: Recheck }
  | { type: "fix"; data: FixResult }
  | { type: "tries"; data: { tries: number; broke: boolean } }
  | { type: "step"; data: Step }
  | { type: "verdict"; data: { broke: boolean; text?: string; judge: Look[] } }
  | { type: "done"; data: Done };

export interface RunView {
  state: "waiting" | "running" | "done" | "failed";
  why: string;
  place: number;
  progress: Progress | null;
  events: Event[];
  next: number;
}

export interface Fix {
  id: string;
  hole: string;
  rule: string;
  label: string;
  diff: { op: "+" | "-" | " "; text: string }[];
}

export interface Catalog {
  holes: { id: string; title: string; what: string; rule: string }[];
  fixes: Fix[];
  example_api: string;
  clean: { false_alarms: number; calls: number; sequences: number } | null;
  model: "off" | "asking" | "ready" | "failed" | "";
  budget_ms: number;
}

export interface Plan {
  title: string;
  ops: { id: string; method: string; path: string; summary: string }[];
  graph: {
    edges: { from: string; output: string; to: string; input: string; how: "schema" | "name" | "guess" }[];
    open: { call: string; input: string }[];
  };
  notes: string[] | null;
  without_rule: string[] | null;
  starter: string;
}

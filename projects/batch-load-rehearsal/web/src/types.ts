export type File = { name: string; feed: string; text: string };
export type Rule = { id: string; name: string; about: string; sql: string };
export type Feed = { id: string; label: string; how: string; columns: string[]; dropped: string[] };
export type Sample = { files: File[]; earlier: File[]; rules: Rule[]; feeds: Feed[]; answers_sql: string };
export type Wrong = { feed: string; record_id: string; problem: string; have: string; should: string };
export type Run = { id: string; name: string; about: string; wrong: number; records: Wrong[]; answers_wrong: string[] };
export type Finding = {
  id: string; kind: string; title: string; evidence: string[]; ask: string; owner: string;
  options: { value: string; label: string; why: string }[]; chosen: string | null;
};
export type Answer = { answer: string; product: string; complaints: number };
export type Event = {
  record_id: string; version: number; feed: string; kind: string; at: string; label: string;
  amount: number | null; limit: number | null; unit: string | null; over: boolean; source: string;
};
export type Batch = {
  batch_id: string; product: string; before: Answer | null; after: Answer | null; should: Answer | null;
  gaps: string[]; events_before: Event[]; events_after: Event[];
};
export type Receipt = { added: number; changed: number; deleted: number; same: number };
export type Report = {
  can_load: boolean; rule_error: string; runs: Run[]; runs_failing: number; findings: Finding[]; open: number;
  files: { name: string; feed: string; label: string; rows: number; ready: number }[]; batches: Batch[]; receipt: Receipt | null;
};
export type Note = {
  sentences: { text: string; records: string[] }[]; gaps: string[]; answer: string; by: "model" | "rules";
  label: string; why: string; sent: object | null;
};
export type Work = { files: File[]; rule: string; decisions: Record<string, string>; receipts: Receipt[] };

export type Verdict =
  "wrong-result" | "not-possible" | "new-route" | "new-wording" | "depends-on" | "not-checked" | "works";
export interface Row {
  id: string; title: string; version?: number; verdict: Verdict; depends_on: string[]; explanation: string;
  words_only_missing: string[]; before?: Verdict | null; repair?: OwnRepair | null;
}
export interface OwnRepair { message: string; markdown: string; states_visited: number; refused: Refused | null }
export interface Summary {
  answers: number; wrong: number; wrong_passed_by_words: number; need_attention: number;
  need_attention_passed_by_words: number;
}
export interface Report {
  build: string; map_hash: string; elapsed_ms: number; summary: Summary; answers: Row[]; could_not_read?: string[];
}
export interface Shown { label: string; kind: string; value: string | null }
export interface Frame {
  screen: string; title: string; controls: Shown[]; tapped: number | null; step: number | null; notice: string | null;
}
export interface Run {
  facts: Record<string, string>; outcome: string; wanted: string; got: string; reason: string;
  changed_outside: string[]; verdict: Verdict; frames: Frame[];
}
export interface Refused { controls: string[]; would_change: string[] }
export interface Repair {
  id: string; answer_id: string; status: string; message: string; build: string; map_hash: string; stale: boolean;
  current_build: string; wording: string; version: number | null; controls: string[]; states_visited: number;
  refused: Refused | null; dropped_notes: string[]; runs: Run[]; steps: string[];
}
export interface Detail {
  answer: string; title: string; verdict: Verdict; depends_on: string[]; explanation: string; runs: Run[];
  version: number; build: string; verified_on: string; goal: string; words_only_missing: string[];
  steps: { number: number; text: string; control: string | null }[]; repair: Repair | null;
}
export interface Overview {
  library: string;
  builds: { build: string; map_hash: string }[]; current: string; next: string | null; answers: number;
  gaps: { id: number; question: string; build: string; reason: string }[];
  facts: Record<string, { label: string; question: string; values: string[] }>;
  waiting: Repair[]; approved_repairs: number; model: boolean;
}
export interface Reply {
  status: "steps" | "question" | "no_verified_answer" | "handed_to_person"; build: string; message: string;
  title: string | null; steps: string[]; conversation_id: string | null; picked_by: string;
  evidence: {
    answer: string; version: number; build: string; map_hash: string; replayed_at: string; approved_by: string;
    approved_at: string; approved_for: string; wording: string; replayed_for: Record<string, string>[];
  } | null;
  question: { fact: string; text: string; choices: { value: string; label: string }[] } | null;
}
export interface Exchange { request: { method: string; params: unknown }; result: unknown; reply: Reply }
export interface Counts {
  questions: number; wrong: number; declined: number; "asked first": number; right: number;
  not_covered: number; not_covered_declined: number;
}
export interface Evaluation {
  elapsed_s: number; test: Counts; tune: Counts;
  rows: { id: number; part: string; question: string; build: string; expected: string; got: string;
    asked: string[]; result: string }[];
}
export interface ScreenCheck {
  scope: string; package: string; could_not_read: string[];
  steps: { step: number; control: string; status: string; note: string }[];
}

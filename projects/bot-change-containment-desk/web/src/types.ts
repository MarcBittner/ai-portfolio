export type Slot = "guia" | "cp_origen" | "cp_destino" | "peso";
export type Grade = "ok_bot" | "ok_human" | "needless_transfer" | "late" | "wrong_queue" | "false_containment";
export interface Intent {
  id: string; name: string; phrases: string[]; slots: Slot[]; action: "answer" | "handoff"; queue: string;
  reply: string; facts: string[];
}
export interface Design {
  intents: Intent[]; threshold: number; margin: number; max_fallbacks: number; max_slot_retries: number;
  alert_words: string[]; alert_queue: string;
}
export interface Case {
  id: string; title: string; messages: string[]; data: Partial<Record<Slot, string[]>>; intent: string;
  outcome: "bot" | "human"; queue: string; max_turns: number; critical: boolean;
}
export interface Settings {
  volumes: Record<string, number>; transfer_cost: number; false_cost: number; rework_cost: number;
  max_regressions: number;
}
export interface Step {
  user: string; reply: string; kind: "ask_slot" | "slot_retry" | "clarify" | "fallback" | "answer" | "handoff";
  why: string; queue: string; intent: string; slot: Slot | ""; options: string[];
  scores: { intent: string; score: number; phrase: string; shared: string[] }[];
}
export interface Result { grade: Grade; reason: string; steps: Step[]; contained: boolean }
export interface Summary {
  total: number; contained: number; resolved: number; good: number; false_containment: number;
  grades: Partial<Record<Grade, number>>; cost: number;
}
export interface Change {
  key: string; label: string; before: string; after: string; intent: string; breaks: string[]; fixes: string[];
  advice: string;
}
export interface Check { id: string; label: string; state: "ok" | "warn" | "block"; detail: string; cases: string[] }
export interface CaseResult { id: string; status: "worse" | "better" | "same"; published: Result; draft: Result }
export interface Report {
  verdict: "unchanged" | "blocked" | "ready"; published: Summary; draft: Summary; changes: Change[]; checks: Check[];
  combined: string[]; cases: CaseResult[];
}
export interface Version { name: string; design: Design; note: string; at: string; summary: Summary | null; release: string }
export interface Suggestion { phrase: string; ok: boolean; fixes: string[]; breaks: string[]; reason: string }
export interface Suggestions { source: "model" | "rules"; label: string; note: string; phrases: Suggestion[] }
export interface State {
  published: Design; draft: Design; cases: Case[]; settings: Settings; versions: Version[]; live: string;
}

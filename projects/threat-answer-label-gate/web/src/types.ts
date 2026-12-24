export type Side = "A" | "B";
export type Severity = "critical" | "major" | "minor";
export type Verdict = "agree" | "disagree" | "not_found";
export type Choice = Side | "same" | "neither";

export interface Evidence { ref: string; date: string; text: string }
export interface Ruling { id: string; basis: string; ruling: "ok" | Severity; reason: string }
export interface Finding {
  id: string; answer: Side; kind: string; value: string; title: string; quote: string; start: number; end: number;
  found_by: "rules" | "model"; verdict: Verdict; severity: Severity | null; because: string; harm: string; evidence: Evidence[];
  ruling: Ruling | null;
  newest: { verdict: Verdict; severity: Severity | null; because: string; evidence: Evidence[] } | null;
}
export interface Unread { id: string; text: string; start: number; end: number; ruling: Ruling | null; severity: Severity | null }
export type Counts = Record<Severity | "not_found" | "agree", number>;
export interface AnswerCheck { findings: Finding[]; unread: Unread[]; counts: Counts; later: Finding[] }
export interface Check {
  as_of: string; newest: string; basis: string; sources: { id: string; ref: string; date: string }[];
  answers: Record<Side, AnswerCheck>; dropped_rulings: string[];
  advice: { choice: Choice | null; headline: string; why: string };
}
export interface ModelClaim { answer: Side; quote: string; kind: string; value: string }
export interface Pair { question: string; a: string; b: string; as_of: string; rulings: Ruling[]; model_claims: ModelClaim[] }
export type Scores = Record<Side, { accuracy: number; usefulness: number }>;
export interface Draft extends Pair { choice: Choice; scores: Scores; note: string; pinned: boolean }
export interface Label extends Draft { id: string; reason: string; sources: { id: string; ref: string; date: string }[] }
export interface Block { rule: string; text: string }
export interface Recheck {
  id: string; holds: boolean; judged_on: string; why: string; dropped_rulings: number;
  changed: { answer: Side; quote: string; verdict: Verdict; was: string; now: string; ref: string }[];
}
export interface Overview { rows: { ref: string; date: string; about: string; says: string }[]; days: string[]; newest: string }
export interface Case { id: string; title: string; asked_on: string; question: string; a: string; b: string }
export interface Sample { cases: Case[]; sources: Overview; labels: Label[]; attack_notice: string; sources_text: string }
export interface ModelRead { used: boolean; note: string; claims: ModelClaim[]; refused: { quote: string; why: string }[] }
export interface Exported { rows: object[]; held_back: { id: string; why: string }[] }

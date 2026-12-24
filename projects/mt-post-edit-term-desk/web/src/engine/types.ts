export type Locale = "de-DE" | "es-ES" | "fr-FR" | "it-IT" | "ja-JP" | "ko-KR";
export type Gender = "m" | "f" | "n";

export interface Form { base: string; gender?: Gender; plural?: string }

/** One meaning of one English term. Two entries with the same term are two readings of it. */
export interface Entry {
  id: string;
  term: string;
  reading: string;
  clues: string[];
  approved: Form | null;
  avoid: Form[];
  options: Form[];
}

export interface Line {
  id: number;
  source: string;
  target: string;
  /** The target as it came from the machine. */
  machine: string;
  confirmed: boolean;
  /** Why a confirmed line came back; empty when it never did. */
  reopened: string;
  /** Reading the linguist picked for a term the rules could not place: term -> entry id. */
  readings: Record<string, string>;
  /** Findings the linguist keeps on purpose: finding stamp -> the reason. */
  kept: Record<string, string>;
}

export interface Occurrence {
  term: string;
  start: number;
  end: number;
  entry: Entry | null;
  candidates: Entry[];
  why: string;
}

export type Kind = "term" | "reading" | "number" | "name" | "style" | "empty";

export interface Edit { text: string; change: string }

export interface Finding {
  key: string;
  kind: Kind;
  blocking: boolean;
  message: string;
  entryId?: string;
  term?: string;
  /** Rule-made edit; null when a rule cannot do it safely. */
  fix: (() => Edit | null) | null;
}

/** Answers of the project team: entry id -> the word that replaces the glossary's. */
export type Decisions = Record<string, Form>;

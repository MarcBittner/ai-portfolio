export type Table = string[][];
export type FileKind = "registration" | "client" | "printed";
export type Mapping = Record<string, number>;

export interface Reg {
  row: number;
  id: string;
  conf: string;
  first: string;
  last: string;
  shown: string;
  title: string;
  company: string;
  email: string;
  type: string;
  status: string;
  state: "live" | "out" | "wait" | "unknown";
  registered: number | null;
  changed: number | null;
  repairs: string[];
}

export interface ClientRow {
  row: number;
  id: string;
  first: string;
  last: string;
  title: string;
  company: string;
  email: string;
  role: string;
}

export interface BadgeText {
  name: string;
  title: string;
  company: string;
  type: string;
}

export interface Badge extends BadgeText {
  row: number;
  no: string;
  conf: string;
  email: string;
}

export interface Rules {
  /** Whose badge is reprinted when only the job title changed. */
  titleReprint: "all" | "client" | "none";
  /** Whose job title goes on the badge of somebody on the client's list. */
  titleFrom: "client" | "registration";
}

export type Answers = Record<string, string>;

export type Action = "new" | "reprint" | "pull" | "leave" | "ask" | "none";

export interface Person {
  key: string;
  name: string;
  action: Action;
  next: BadgeText | null;
  conf: string;
  email: string;
  keep: Badge | null;
  pull: Badge[];
  reasons: string[];
  regRows: number[];
  clientRow: number | null;
  questions: string[];
}

export interface Evidence {
  source: string;
  facts: [string, string][];
}

export interface Question {
  id: string;
  title: string;
  why: string;
  toClient: string;
  evidence: Evidence[];
  options: { value: string; label: string }[];
  answer?: string;
}

export interface Accounts {
  registration: { badge: number; merged: number; cancelled: number; waitlisted: number; ask: number; unreadable: number };
  printed: { leave: number; reprint: number; pull: number; ask: number; unreadable: number };
}

export interface Plan {
  people: Person[];
  questions: Question[];
  answered: Question[];
  accounts: Accounts;
  counts: Record<Exclude<Action, "none">, number>;
  headcount: number;
  /** Set when so many printed badges are missing from the export that the export itself is in doubt. */
  incomplete: { missing: number; printed: number; examples: string[] } | null;
}

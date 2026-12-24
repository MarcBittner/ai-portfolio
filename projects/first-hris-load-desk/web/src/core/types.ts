export type Src = "sheet" | "payroll" | "ledger" | "logins";
export type FileKey = Src | "divisions";
export type Texts = Record<FileKey, string>;

export interface PersonName { given: string; surname: string; preferred?: string }

export interface Rec {
  id: string;
  src: Src;
  line: number;
  no: string;
  name: PersonName;
  emails: string[];
  workEmail?: string;
  division?: string;
  role?: string;
  type?: string;
  start?: string;
  end?: string;
  /** Yearly pay as written: full-time figure in the HR sheet, actual figure in payroll. */
  annual?: number;
  fte?: number;
  dayRate?: number;
  last?: string;
  enabled?: boolean;
  shared?: boolean;
}

export interface Division { id: string; code: string; aliases: string[]; minutes: number }
export interface Problem { file: FileKey; line: number; text: string }
export interface Data { recs: Rec[]; divisions: Division[]; problems: Problem[] }

export type Kind = "SAME" | "TWICE" | "LEFT" | "GHOST" | "NOPAY" | "TYPE" | "PAY" | "START" | "DIVISION";
export type Role = "people" | "payroll" | "partner";
export type Owned = "name" | "division" | "type" | "start" | "pay";
export type OwnerSrc = "sheet" | "payroll";

export interface Policy {
  asOf: string;
  payDate: string;
  owners: Record<Owned, OwnerSrc>;
  /** A yearly pay difference up to this amount is settled by the owner rule without asking anyone. */
  payTolerance: number;
  startTolerance: number;
  superRate: number;
  holdPercent: number;
  peopleMinutes: number;
  payrollMinutes: number;
  partnerMinutes: Record<string, number>;
  minutes: Record<Kind, number>;
  holdMinutes: number;
}

export interface Option { id: string; label: string; effect: string }
export interface Question {
  key: string;
  kind: Kind;
  people: string[];
  who: string;
  divisions: string[];
  role: Role;
  minutes: number;
  title: string;
  why: string;
  atRisk: number;
  options: Option[];
  input?: { kind: "money" | "date"; label: string };
  evidence: Record<string, string>;
  /** Set when an earlier answer was given on evidence that has since changed. */
  reopened?: { was: string; changes: string[] };
}

export interface Answer {
  key: string;
  kind: Kind;
  who: string;
  choice: string;
  value?: string;
  label: string;
  evidence: Record<string, string>;
  role: Role;
  division: string;
  /** Minutes used on this question so far, counting earlier answers that had to be given again. */
  spent: number;
}
export interface Hold { id: string; who: string; division: string; minutes: number }

export interface Person {
  key: string;
  name: string;
  preferred: string;
  recs: Rec[];
  division?: string;
  role?: string;
  type?: string;
  start?: string;
  end?: string;
  rate?: number;
  fte: number;
  dayRate?: number;
  workEmail?: string;
  /** in: works here. out: left or not real. open: a question decides it. */
  state: "in" | "out" | "open";
  startsLater: boolean;
  held: boolean;
  from: Record<string, string>;
  settled: { text: string; yearly: number }[];
  jobs: string[];
  open: string[];
}

export interface SystemCount { src: Src; says: number; extra: number; byDesign: number; missing: number; missingNames: string[]; extraNames: string[]; roster: number }
export interface Roster {
  people: Person[];
  questions: Question[];
  systems: SystemCount[];
  low: number;
  high: number;
  loginsToClose: { login: string; who: string; why: string }[];
  notes: string[];
  /** Answers whose question no longer exists in the exports. */
  unused: string[];
}

export interface DivisionPlan {
  id: string;
  size: number;
  held: number;
  holdLimit: number;
  open: number;
  verdict: "ready" | "can" | "next";
  loads: number;
  answer: string[];
  hold: string[];
  minutes: Record<Role, number>;
  reason: string;
}
export interface Plan {
  divisions: DivisionPlan[];
  loads: number;
  loadsNow: number;
  total: number;
  left: { people: number; payroll: number; partner: Record<string, number> };
  use: { people: number; payroll: number };
  exact: boolean;
}

export type Totals = { lockedOut: number; leaked: number; unproven: number; rightlyOpen: number; rightlyRefused: number };
export type Step = { ask: string; say: string; ok: boolean };
export type Decision = { open: boolean; steps: Step[] };
export type Read = { date: string; address: string; network: string; title: string; issued: string; free: boolean; count: number };
export type Change = { kind: string; [key: string]: unknown };
export type Fix = { label: string; note: string; change: Change };
export type Cause = {
  id: string; kind: string; headline: string; explain: string; who: string[]; lockedOut: number; leaked: number;
  example: { read: Read; title: string; reader: string; live: Decision; owed: Decision }; fixes: Fix[];
};
export type RightRefusal = { who: string; why: string; reads: number; rowId: string | null; until: string | null };
export type Version = { number: number; at: string; what: string; reason: string | null; lockedOut: number; leaked: number };
export type Named = { id: string; name: string };
export type State = {
  stamp: string; version: number; from: string; to: string; graceDays: number; packageRule: "Today" | "IssueDate"; totals: Totals; librariesLockedOut: number;
  logLines: number; linesReplayed: number; mismatches: string[]; causes: Cause[]; rightRefusals: RightRefusal[]; wrongStretches: number;
  versions: Version[]; libraries: Named[]; titles: Named[]; store: string; copy: unknown;
};
export type Effect = { kind: string; who: string; what: string; why: string; reads: number };
export type Preview = { stamp: string; version: number; what: string; before: Totals; after: Totals; harms: Effect[]; gains: Effect[]; blocked: boolean; unseen: string | null };
export type Verdict = "RightlyOpen" | "RightlyRefused" | "LockedOut" | "Leaked" | "Unproven";
export type CheckAnswer = { live: Decision; owed: Decision; verdict: Verdict };
export type Question = { address: string; network: string; title: string; issued: string; read: string };
export type Tables = {
  customers: string; titles: string; collections: string; agreements: string; accessRows: string; ranges: string; log: string; graceDays: number; packageRule: "Today" | "IssueDate";
};

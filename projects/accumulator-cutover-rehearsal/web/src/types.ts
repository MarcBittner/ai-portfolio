export type Plan = {
  dual: number; copy: number; source: "claims" | "balances"; rate: number; dies: boolean; first: number; share: number; all: number;
  stop: number | null; back: number | null; key: "none" | "number" | "version";
};
export type Pair = [number, number]; // cents of deductible and out-of-pocket left
export type Kind = "wrong" | "unfinished" | "blind" | "luck" | "no-way-back" | "go" | "back";
export type Day = { day: number; name: string; move: number; old: number; asked: number; file: "pharmacy" | "resent" | null; differ: [number, number, number] | null };
export type Report = {
  plan: Plan;
  verdict: { kind: Kind; title: string; text: string; fix: Partial<Plan> | null; fix_label: string; before: number; after: number | null };
  answers: { old: number; new: number }; wrong: { move: number; old: number }; today: { answers: number; wrong: number };
  causes: { id: string; text: string; answers: number; move: boolean }[];
  days: Day[]; ready: number | null; copied: number; hold: number;
  people: { member: string; answers: number; cause: string; by: "old" | "new"; said: Pair; right: Pair }[]; people_total: number;
  changes: { member: string; old: Pair; new: Pair; right: Pair }[]; changes_total: number;
  members: number; claims: number; live: number; runbook: string;
};
export type TraceLine = {
  t: number; when: string; kind: string; claim: string; version: number; member: string; year: number; ded: number; oop: number;
  old: Pair; new: Pair; right: Pair; row: string; wrong: "old" | "new" | null;
};
export type Trace = { member: string; family: string[]; begin: { old: Pair; right: Pair; row: string }; lines: TraceLine[]; total: number;
  ledger: { claim: string; version: number; member: string; when: string; right: Pair; has: Pair | null }[] };

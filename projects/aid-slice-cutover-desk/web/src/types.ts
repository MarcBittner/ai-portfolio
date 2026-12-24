export type Owner = "old" | "new";
export type RowState = "in-step" | "not-arrived" | "does-not-fit" | "changed-behind";

export interface Check { id: string; label: string; pass: boolean; detail: string }
export interface Side { annual: number; status: string; credits: number; amount: number; note: string; version: number; writer: string }
export interface Row { studentId: string; campus: string; old: Side; new: Side; oldBytes: string; state: RowState; detail: string }
export interface Comparison { studentId: string; kind: string; annual: number; credits: number; status: string; old: number; new: number; cause: string }
export interface Difference { cause: string; title: string; why: string; count: number; paidMore: number; accepted: boolean; samples: Comparison[] }
export interface JournalEntry { seq: number; at: string; kind: string; text: string }

export interface SliceState {
  owner: Owner;
  epoch: number;
  arithmetic: "exact" | "like-old-program";
  gate: { direction: string; open: boolean; checks: Check[] };
  evidence: { traffic: string; compared: number; matched: number; differences: Difference[]; kinds: { kind: string; count: number }[]; acceptedUnder: string };
  relay: { up: boolean; waiting: number; parked: number };
  payment: { wouldPay: number; shouldPay: number; wrongBy: number; wrongRows: number };
  rows: Row[];
  journal: JournalEntry[];
}

export interface ExtractResult {
  open: boolean;
  rows: number;
  inStep: number;
  checks: Check[];
  findings: { key: string; state: RowState; detail: string }[];
  moneyColumn: string | null;
  oldTotal: number | null;
  newTotal: number | null;
}

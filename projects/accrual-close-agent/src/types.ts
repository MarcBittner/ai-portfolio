export type Period = "2026-11" | "2026-12";
export type TeamId = "harbor" | "cedar";
export type Source = "ledger-a" | "ledger-b" | "card";

export interface Txn {
  id: string;
  source: Source;
  rawName: string;
  date: string;
  service: string;
  cents: number;
  account: string;
  memo: string;
  doc: string;
}

export interface Vendor {
  id: string;
  name: string;
  aliases: string[];
  account: string;
  history: number[];
  contract?: { cents: number; ends: string; note: string };
}

export interface Policy {
  limitCents: number;
  tolerancePct: number;
  annualAsPrepaid: boolean;
  alwaysAsk: string[];
}

export interface Check { label: string; ok: boolean; detail: string }

export interface Line { account: string; debitCents: number; creditCents: number }

export interface Entry {
  id: string;
  period: Period;
  vendorId: string;
  kind: "accrual" | "prepaid" | "reversal";
  memo: string;
  lines: Line[];
  by: "agent" | "person";
}

export type Effect =
  | { type: "accrue"; cents: number }
  | { type: "skip" }
  | { type: "prepaid" }
  | { type: "expense" }
  | { type: "alias"; vendorId: string }
  | { type: "newVendor" }
  | { type: "duplicate" }
  | { type: "keepBoth" };

export interface Option { id: string; label: string; effect: Effect }

export type Status = "posted" | "waiting" | "clear" | "skipped";

export interface Task {
  id: string;
  vendorId: string | null;
  title: string;
  status: Status;
  outcome: string;
  cents: number;
  question?: string;
  options?: Option[];
  allowAmount?: boolean;
  checks: Check[];
  evidence: Txn[];
  usedRule?: string;
  answered?: boolean;
}

export interface Rule {
  id: string;
  text: string;
  topic: string;
  vendorId: string | null;
  rawName?: string;
  effect: Effect;
  from: Period;
}

export interface VarianceRow { account: string; actualCents: number; budgetCents: number }

export interface Proposal { changes: Partial<Policy>; summary: string[]; by: string }

export interface View {
  team: TeamId;
  teamName: string;
  teamBlurb: string;
  period: Period;
  ran: boolean;
  policy: Policy;
  vendors: { id: string; name: string }[];
  txns: (Txn & { vendor: string | null })[];
  tasks: Task[];
  entries: Entry[];
  rules: Rule[];
  variance: VarianceRow[];
  trueUps: { vendor: string; accruedCents: number; billedCents: number }[];
  log: string[];
}

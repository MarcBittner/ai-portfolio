export type Terms = { seats: number; effective: string };
export type Application = { invoice: string; cents: number };
export type Match = { ref: string; applications: Application[]; feeCents: number; stopHalfway?: boolean };
export type Wire = { ref: string; date: string; payer: string; memo: string; cents: number };
export type Tie = { id: string; label: string; source: number; ledger: number; difference: number; reason: string; planned: boolean };
export type Invoice = { id: string; label: string; issued: string; cents: number; openCents: number };
export type RevenueLine = { kind: string; label: string; earned: number[]; posted: number[] };
export type Entry = {
  id: number;
  date: string;
  memo: string;
  lines: { account: string; debit: number; credit: number }[];
};
export type State = {
  stage: 'change' | 'match' | 'close' | 'done';
  customer: string;
  contract: { start: string; end: string; seats: number; seatPriceCents: number };
  openMonth: string | null;
  change: Terms & { signedOn: string; posted: boolean; days: number; termDays: number; cents: number };
  catchUpCents: number;
  ties: Tie[];
  revenue: { months: { month: string; closed: boolean }[]; lines: RevenueLine[] };
  invoices: Invoice[];
  wire: (Wire & { posted: boolean }) | null;
  entries: Entry[];
  balances: Record<string, number>;
};
export type Proposal = {
  applications: Application[];
  feeCents: number;
  source: 'model' | 'rule';
  note: string;
  options: string[];
};

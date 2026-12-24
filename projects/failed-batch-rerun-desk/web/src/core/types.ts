export type Row = {
  instance: string; time: string; record: string; key: string; parent: string; keySent: boolean; amount: number;
  status: number; code: string; message: string;
};
/** What to do with a failed record. */
export type Action = "send" | "lookup" | "done" | "person" | "held";
export type Item = Row & { action: Action; group: string; reason: string; attempts: number; signIn: boolean; needs: "" | "person" | "lookup" };
export type Other = { name: string; calls: number; seconds: number; from: number; to: number };
export type Setup = {
  limit: number; spare: number; others: Other[]; seconds: Record<string, number>; start: number; cutoff: number; first: string; naive: number;
};
export type Outcome = "in" | "twice" | "exists" | "failed" | "waiting" | "unknown";
/** What the practice account holds: how many records there are for each key, and which records still have bad data. */
export type Ledger = { have: Map<string, number>; bad: Set<string> };

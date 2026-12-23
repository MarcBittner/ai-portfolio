export type Books = "all" | "US" | "UK" | "DE";
export type Method = "agent" | "reviewed";
export interface Month { id: string; name: string }
export interface Row { label: string; account: string | null; values: string[] }
export interface Report { months: Month[]; rows: Row[]; eliminated: string[] | null }
export interface TraceLine {
  id: string; company: string; date: string; memo: string; amount: string; currency: string; rate: string; usd: string;
}
export interface Trace { lines: TraceLine[]; total: string; cell: string; ties: boolean }
export interface Change {
  kind: string; id: string; company: string; account: string; memo: string; amount: string; currency: string;
}
export interface Check { name: string; passed: boolean; detail: string[] }
export interface SyncState {
  pending: Change[];
  history: { method: Method; published: boolean; summary: string }[];
  checks: Check[];
  published?: boolean;
  changed?: { month: string; account: string }[];
}

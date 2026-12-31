export type Fn = (...args: never[]) => unknown;
export type Case = { name: string; args: unknown[]; expected: unknown; added?: boolean };
export type FileChange = { path: string; before: string; after: string };
export type Change = { note: string; fn: Fn; source: string; extra?: FileChange[]; inputTokens: number; outputTokens: number };
export type Ticket = {
  id: string; client: string; title: string; ask: string; path: string; base: string;
  cases: Case[]; attempts: Change[]; reviewHours: number;
};
export type Limits = { attempts: number; costDollars: number; lines: number };
export type Prices = { inputPerM: number; outputPerM: number; reviewHour: number };

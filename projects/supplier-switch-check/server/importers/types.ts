export type Format = "mastercard-open-finance-us" | "fdx" | "csv";
export type Direction = "in" | "out";
export type Outcome = "used" | "joined" | "dropped" | "not_understood";

/** The three rules the first draft of the new importer does not have yet. */
export interface Rules { direction: boolean; join_pending: boolean; own_transfers: boolean }
export const ALL_RULES: Rules = { direction: true, join_pending: true, own_transfers: true };
export const DRAFT_RULES: Rules = { direction: false, join_pending: false, own_transfers: false };

/** One person in one supplier file, kept exactly as it came. */
export interface Entry { person: string; format: Format; fetched_at: string | null; payload: Record<string, unknown> }

export interface Account { id: string; kind: "deposit" | "card"; name: string; mask: string | null; balance_cents: number | null }
export interface CanonicalRecord {
  ref: number; account: string; date: string; cents: number; direction: Direction; text: string; status: "posted" | "pending";
}
export interface Fate { ref: number; outcome: Outcome; reason: string }
export type Counts = Record<Outcome, number>;

export interface Imported {
  person: string; supplier: Format; fetched_at: string | null;
  accounts: Account[]; records: CanonicalRecord[]; fates: Fate[]; counts: Counts; problems: string[];
}

/** What a reader of one format hands over before the shared rules run. `sign` is null when the format names the direction itself. */
export interface Draft {
  accounts: (Account & { unusable?: string })[];
  rows: DraftRow[];
  problems: string[];
}
export type DraftRow =
  | { ref: number; ok: false; outcome: "dropped" | "not_understood"; reason: string }
  | { ref: number; ok: true; key: string; record: CanonicalRecord };

export class NotRecognised extends Error {}

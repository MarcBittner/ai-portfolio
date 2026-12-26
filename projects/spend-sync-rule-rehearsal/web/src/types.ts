export interface Account { id: string; name: string; kind: "expense" | "asset" | "clearing"; active: boolean }
export interface Card { id: string; date: string; person: string; merchant: string; kind: string; amount: number; team: string }
export interface Booking { id: string; date: string; travel: string; person: string; supplier: string; kind: string; amount: number; cancelled: boolean; team: string }
export interface Line { ref: string; key: string; run: string; period: string; account: string; team: string; amount: number }
export interface Rules { double: string; team: string; key: string; cancelled: string; later_trips: string; equipment: string; merchants: Record<string, string> }
export interface Book {
  today: string; period: string; accounts: Account[]; people: { person: string; start: string; team: string }[]; cards: Card[]; bookings: Booking[];
  ledger: Line[]; equipment_limit: number; live: Rules; draft: Rules;
}
export type Cause = "trip_twice" | "run_twice" | "missing" | "team" | "unmapped" | "cancelled" | "later_trip" | "equipment" | "account" | "period" | "amount";
export interface Break { cause: Cause; ref: string; refs: string[]; amount: number; period: string; now?: string[]; right?: string }
export interface Entry { ref: string; key: string; period: string; locked: string | null; net: number; lines: { account: string; team: string; amount: number }[] }
export interface Summary {
  now: { spend: number; earlier: number; breaks: Break[] };
  trial: { spend: number; earlier: number; breaks: Break[]; fresh: Break[]; entries: Entry[]; safe_to_repeat: boolean };
  teams: { team: string; now: number; then: number }[];
  ready: boolean;
  options: Record<string, Record<string, { left: number; amount: number }>>;
  unmapped: { merchant: string; kind: string; amount: number; largest: number; charges: number }[];
}
export interface Posted { ledger: Line[]; sent: number; skipped: number; left: number; dropped: boolean }
export interface Suggestion { merchant: string; account: string | null; reason: string; by: "model" | "rules"; rejected: string; amount: number; charges: number }
export type RuleName = "double" | "team" | "key" | "cancelled" | "later_trips" | "equipment" | "merchants";

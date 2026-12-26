export type Status = "waiting" | "drafted" | "person" | "agreed" | "billing_unknown" | "renewed";

export interface Offer {
  id: number; rung: number; discount_bp: number; years: number; prepay: boolean; seats: number;
  unit_cents: number; total_cents: number; valid_until: string; seats_held: boolean; by_person: boolean;
}
export interface Draft extends Offer { text: string; source: string; note: string }
export interface Reading {
  discount_bp: number | null; seats: number | null; price_objection: boolean; person: string | null;
  source: string; note: string;
}
export interface Step { name: string; condition: string; unit_cents: number; under_floor: boolean }
export interface Message { id: number; sender: "agent" | "customer"; body: string; sent_on: string }
export interface Account {
  id: number; name: string; contact: string; lang: "en" | "de"; seats: number; active_seats: number;
  unit_cents: number; floor_cents: number; status: Status; person_reason: string | null; person_price: boolean;
  days_left: number; contract_cents: number; reading: Reading | null; messages: Message[]; steps: Step[];
  on_table: Offer; draft: Draft | null;
  billing_orders: { order_key: string; seats: number; years: number; total_cents: number }[];
}
export interface Desk {
  accounts: Account[];
  totals: { up_for_renewal_cents: number; renewed_cents: number; renewed: number };
}

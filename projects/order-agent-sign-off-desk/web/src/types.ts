export type Line = { on: string[]; limit: number | null };
export type Terms = {
  orders: number; rate: number; running: number; build: number; confirm: number; audit: number; repair: number; accept: number;
};
export type Reading = Record<string, unknown>;
export type Check = {
  id: string; name: string; control: boolean; on: boolean; stops: number; wrong: number; wrong_value: number; needless: number; minutes: number;
};
export type Case = {
  id: string; period: string; customer: string; value: number; minutes: number; wrong: boolean; stopped_by: string[]; note: string;
  unread: boolean; by_model: boolean;
};
export type Kind = "nothing" | "stop" | "not-worth" | "untested" | "used" | "confirm" | "go";
export type Replay = {
  line: Line; period: string; where: string; next: { id: string; label: string } | null;
  periods: { id: string; label: string; cases: number; opened: boolean; proof: boolean }[];
  checks: Check[];
  counts: { cases: number; alone: number; stopped: number; wrong: number; wrong_value: number; stopped_wrong: number; largest: number };
  verdict: { kind: Kind; title: string; text: string; bound: number; alone: number };
  money: { baseline_hours: number; net_hours: number; net_quarter: number; first_year: number; payback_months: number | null };
  terms: Terms;
  repair: { id: string; name: string; catches: number; needless: number; minutes: number } | null;
  trimmed: (Line & { dropped: string[] }) | null;
  cases: Case[]; hidden: number; own: boolean; model: boolean;
  memo: { ready: boolean; text: string };
};
export type Items = { sku: string; qty: number; price: number }[];
export type Checked = {
  text: string; order_id: string | null; source: string; trouble: string | null; sent: string | null; refused: string[];
  reading: Reading | null;
  kept: Record<string, string> & { lines: { sku: string; item: string; qty: string; price: string }[] };
  values: { po_number: string | null; buyer: string | null; tax_id: string | null; quote: string | null; rev: number | null;
    currency: string | null; total: number | null; start: string | null; terms: number | null; lines: Items };
  quote: { id: string; rev: number; customer: string; currency: string; start: string; terms: number; lines: Items } | null;
  account: { id: string; name: string; tax_id: string } | null;
  booking: Booking | null; blocked: string | null; person: boolean;
  fails: { id: string; name: string; why: string; active: boolean }[];
  desk: { booked: Booking | null; minutes: number; note: string; wrong: string[] } | null;
};
export type Booking = { account: string; currency: string; start: string; terms: number; lines: Items };

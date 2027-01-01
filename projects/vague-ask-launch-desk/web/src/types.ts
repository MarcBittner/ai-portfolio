export type Option = { key: string; label: string; fits: number; left: number };
export type Question = {
  id: string; title: string; quotes: string[]; past: string[]; waiting: string[]; of: number;
  best: string | null; takes_number: boolean; options: Option[];
};
export type Row = {
  id: string; requested_on: string; customer: string; plan: string; customer_months: number; unpaid_invoices: number;
  order_id: string; item: string; ordered_on: string; delivered_on: string; amount: number; decided: string;
  days_since_order: number; days_since_delivery: number; days_since_last_credit: number | null; earlier_on_order: number;
};
export type PastRow = Row & { possible: string[]; because: string[] };
export type Live = {
  row: Row; version: number; outcome: string | null; who: "rule" | "person" | null; possible: string[];
  because: string[]; would_now: string[] | null;
  questions: { id: string; title: string; quotes: string[]; answered: boolean }[];
};
export type Sentence = {
  quote: string; rule: string | null; outcome: string | null; note: string; added: boolean;
  words: { id: string; word: string; state: "exact" | "answered" | "open"; label: string }[];
};
export type Desk = {
  ask: string; sentences: Sentence[]; outcomes: Record<string, string>; sample: boolean;
  reading: { by: string; reader: string; why: string };
  total: number; auto: number; hand: number; hand_amount: number; agree: number; compared: number;
  questions: Question[];
  answered: { id: string; title: string; label: string; by: "past" | "you"; quotes: string[] }[];
  idle: { id: string; title: string; quotes: string[] }[];
  from_past: { count: number; left_questions: number; hand: number };
  message: string;
  odd: { rows: string[]; rule: null | { field: string; value: string; outcome: string; hits: number; of: number; explains: number } };
  versions: { n: number; released: string[]; differ: string[]; held_past: number }[];
  changed: boolean; next_week: number; live: Live[]; rows: PastRow[]; csv: string;
};
export type Event = { kind: string; [k: string]: unknown };
export type Answer = { id: string; seq: number; events: Event[]; desk: Desk };

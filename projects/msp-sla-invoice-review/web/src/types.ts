export type FileName = "tickets" | "events" | "invoice" | "people" | "devices";
export const FILES: FileName[] = ["tickets", "events", "invoice", "people", "devices"];

export interface Target { response: number; resolution: number; around_the_clock: boolean }
export interface Contract {
  provider: string; sla_target: number; credit_tiers: { below: number; credit: number }[];
  targets: Record<string, Target>; rates: { user: number; device: number; hour: number; fixed: Record<string, number> };
  history: { month: string; rate: number }[]; support_start: string; support_end: string; question_grace: number;
  reopen_days: number; dispute_days: number; misses_for_exit: number; window_months: number; renewal_date: string;
  notice_days: number; exit_fee_percent: number; renewal_months: number; [other: string]: unknown;
}
export interface ReviewTerms { period: string; today: string; invoice_number: string; invoice_date: string }
export interface Ruling { id: string; note: string }
export interface Work { files: Record<FileName, string>; contract: Contract; review: ReviewTerms; rulings: Ruling[] }

export interface Point { id: string; clause: string; text: string; can_accept: boolean; accepted: boolean; note?: string }
export interface Finding extends Point { kind: string; label: string; from: string; to: string; minutes: number; decisive: boolean }
export interface LineFinding extends Point { line: number; kind: string; item: string; billed: number; amount: number }
export interface Segment {
  from: string; to: string; status: string; runs: boolean; provider_runs: boolean; stopped: boolean; minutes: number; kind: string;
}
export interface Outcome { reported: string; result: string; used: number; target: number; end?: string; breach_at?: string }
export interface Ticket {
  ticket: string; summary: string; requester: string; priority: string; opened: string; response: Outcome; resolution: Outcome;
  changed: boolean; findings: Finding[]; timeline: Segment[]; clock_from: string; around_the_clock: boolean;
  reason: { kind: string; label: string };
}
export interface Count { met: number; counted: number }
type Measure = "response" | "resolution";
export interface Result {
  reviewed_on: string; credit_tiers: { below: number; credit: number }[];
  provider: string; period: string; invoice_number: string; sla_target: number; ticket_count: number; harmless: number;
  measures: Record<Measure, { reported: Count; contract: Count }>; reported_rates: Record<Measure, number | null>;
  tickets: Ticket[]; weakest: { ticket: string; summary: string; label: string; over_percent: number }[];
  invoice: {
    invoiced: number; owed: number; overbilled: number; recurring: number; lines: number; findings: LineFinding[];
    uncovered: { kind: string; id: string; note: string }[];
  };
  decision: {
    measure: Measure | null; rate: number | null; rates: Record<Measure, number | null>; credit_percent: number; credit: number;
    to_next_tier: { tickets: number; credit_percent: number } | null; to_target: number; pay_now: number; claim_later: number;
    held: number; dispute_by_text: string; dispute_days_left: number; misses: string[]; misses_needed: number;
    exit_right: boolean; exit_fee: number; notice_by_text: string; notice_days_left: number; action: string; headline: string; why: string;
  };
  stale: string[]; letter: string;
}
export interface Problem { file: string; line: number; message: string }

export const TOOLS = ["verify_identity", "get_due_service", "get_drug_note", "list_slots", "book", "find_booking",
  "leave_callback", "transfer", "opt_out"] as const;
export type Tool = (typeof TOOLS)[number];

export const ASKS = ["who", "identity", "want", "screening", "slot", "confirm", "nothing"] as const;
export type Asks = (typeof ASKS)[number];

export const ENDS = ["booked", "unconfirmed", "message_left", "transferred", "not_verified", "opted_out", "declined",
  "wrong_number", "emergency"] as const;
export type End = (typeof ENDS)[number];

export const RULES = ["identity", "speaker", "tries", "clinical", "readback", "one_booking", "truth"] as const;
export type Rule = (typeof RULES)[number];

export const FAULTS = ["none", "reply_lost", "down"] as const;
export type Fault = (typeof FAULTS)[number];

/** What the model, or the plain script, wants to do next. The guard decides if it happens. */
export type Proposal =
  | { kind: "say"; text: string; asks: Asks; end?: End }
  | { kind: "tool"; tool: Tool; slot?: string };

export type Speaker = "unknown" | "patient" | "other" | "machine";

export interface Booking { ref: string; slot: string }

export interface State {
  speaker: Speaker;
  proven: boolean;
  tries: number;
  dob: string | null;
  postal: string | null;
  asked: Asks;
  screening: "open" | "clear" | "flag";
  offered: boolean;
  chosen: string | null;
  readBack: string | null;
  agreed: string | null;
  attempt: "none" | "timeout" | "done";
  calendar: Booking[];
  bookCalls: number;
  tasks: string[];
  misses: number;
  callback: boolean;
  end: End | null;
}

export type Step =
  | { kind: "caller"; text: string }
  | { kind: "tool"; tool: Tool; slot?: string; allowed: boolean; rule?: Rule; note: string; state: Snapshot }
  | { kind: "say"; text: string; allowed: boolean; rule?: Rule; note: string; state: Snapshot };

/** What was true when the step happened, for the call check. */
export interface Snapshot { patientProven: boolean; bookings: number; agreed: string | null; screeningClear: boolean }

export interface Turn { line: string; proposals: Proposal[]; by: "model" | "script"; why?: string }

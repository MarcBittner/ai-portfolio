export type Outcome = "ask" | "authorize" | "deny" | "refer" | "duplicate";
export type Status = "open" | "unknown" | "authorized" | "denied" | "referred" | "duplicate";
export type Fault = "none" | "lost_reply" | "not_saved";

export interface Turn { who: "Worker" | "Shop"; text: string }
export interface Heard { part: string | null; quote: string; inferred: boolean }
export interface Reading {
  contract: string | null; vin8: string | null; repair_order: string | null; odometer: number | null;
  labor_rate: number | null; cause: string | null; work_started: boolean | null;
  quotes: Record<string, string>; lines: Heard[];
}
export interface Line {
  part: string; name: string; asked: number; paid: number; hours: number; hours_paid: number;
  status: "approved" | "denied"; clause: string; why: string; notes: string[];
}
export interface Check { key: string; label: string; ok: boolean; clause: string; detail: string }
export interface Decision {
  outcome: Outcome; reason: string; clause: string; missing: string[]; checks: Check[]; lines: Line[];
  asked: number; subtotal: number; deductible: number; total: number;
}
export interface Contract {
  number: string; plan_text: string; vehicle: string; vin8: string; start: string; end: string;
  max_odometer: number; last_odometer: number; deductible: number; rate_cap: number; vehicle_value: number;
}
export interface Call {
  id: string; title: string; status: Status; number: string | null; transcript: Turn[]; contract: Contract;
  reading: Reading | null; decision: Decision | null; say: string; steps: string[];
  heard_by: { source: "model" | "rules"; label: string; note: string } | null;
}
export interface Saved { number: string; contract: string; repair_order: string; total: number }
export interface State { calls: Call[]; administrator: Saved[]; clauses: Record<string, string> }
export interface ReplayRow {
  id: string; title: string; human: Outcome; human_total: number; worker: Outcome; worker_total: number;
  verdict: "same" | "amount" | "handed" | "wrong"; difference: number | null; why: string; source: "model" | "rules";
  said: string[]; deductible: number; lines: { name: string; hours_paid: number; paid: number }[];
}
export interface Replay { rows: ReplayRow[]; summary: Record<ReplayRow["verdict"], number> }

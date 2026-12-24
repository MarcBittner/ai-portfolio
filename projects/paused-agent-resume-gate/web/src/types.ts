export type Call = { tool: string; tenant: string; member: string; amount_cents: number };
export type Verdict = "done" | "closed" | "send" | "resend_same_key" | "look_up" | "adopt" | "withdraw" | "wait"
  | "blocked" | "ask_person" | "reapprove";
export type Action = {
  id: number; member: string; plan: string; kind: "credit" | "message"; verdict: Verdict; reason: string;
  needs_person: boolean; approval: { call: Call; at: string; valid_hours: number } | null; current_call: Call | null;
  sent_call: Call | null; key: string | null; attempt_at: string | null; receipt: string | null;
  digest: string | null; changes: string[];
};
export type Audit = {
  wrong: { member: string; over_cents: number; payments: number[]; should_cents: number }[];
  over_cents: number; paid: number; total_cents: number;
};
export type Run = {
  id: number; amenity: string; first_day: string; last_day: string; days: number; status: string;
  left_out: { member: string; reason: string }[]; actions: Action[]; audit: Audit;
  events: { id: number; at: string; actor: string; text: string }[];
};
export type Member = {
  id: string; plan: string; dues_cents: number; pays: string; status: string; desk_credit: string;
};
export type Term = { value: number | null; quote: string };
export type Policy = {
  version: number; text: string; reader: string; note: string; ms: number;
  terms: { min_days: Term; percent: Term; cap_cents: Term; approval_hours: Term };
};
export type State = {
  sample: string; now: string; runs: number[]; run: Run; members: Member[]; policy: Policy;
  model_connected: boolean; exit_code?: number;
};
export type Evidence = { title: string; note: string; rows: { at: string; amount_cents: number }[] };
export type Checked = {
  actions: { id: string; tool: string; verdict: Verdict; reason: string; needs_person: boolean }[];
  worker: number; person: number;
};

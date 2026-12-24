export type Partner = "A" | "B";

export const BEHAVIOURS = ["pays", "timeout_paid", "timeout_rejected", "timeout_lost", "rejects", "crash"] as const;
export type Behaviour = (typeof BEHAVIOURS)[number];

export const ACTIONS = ["check", "resend", "reroute", "refund", "restart"] as const;
export type Action = (typeof ACTIONS)[number];

/** stopped: the worker died between calling a partner and writing down the answer. */
export type Status = "stopped" | "unknown" | "rejected" | "completed" | "refunded";

export type Account = "customer" | "onramp" | "wallet" | "partnerA" | "partnerB" | "recipient";

export interface HistoryEvent {
  seq: number;
  type: "scheduled" | "completed" | "timed_out" | "no_record" | "crashed" | "replayed" | "decision" | "refused";
  step: string;
  detail: string;
}

export interface Posting {
  seq: number;
  step: string;
  from: Account;
  to: Account;
  cents: number;
}

export interface Transfer {
  id: string;
  recipient: string;
  cents: number;
  status: Status;
  partner: Partner;
  position: Record<Account, number>;
  bankPayments: number;
  history: HistoryEvent[];
  postings: Posting[];
  requests: Record<Partner, number>;
}

export type HoldReason = "opted_out" | "repaid" | "duplicate_phone" | "weekly_cap" | "quiet_hours";
export type Phase = "queued" | "unconfirmed" | "done";
export type Delivery = "none" | "unknown" | "delivered";

export interface Row {
  id: string;
  phone: string;
  city: string;
  localTime: string;
  listedCents: number;
  verdict: { send: boolean; reason: HoldReason | null; detail: string; amountCents: number } | null;
  delivery: Delivery;
  note: string;
}

export interface Copy {
  template: string;
  preview: string;
  source: "model" | "rules";
  label: string;
  checked: string;
}

export interface View {
  phase: Phase;
  checked: boolean;
  listedAt: string;
  now: string;
  rows: Row[];
  copy: Copy;
  counts: { listed: number; send: number; hold: number; wrongIfSentAsListed: number; delivered: number; secondTexts: number };
  blindResend: { secondTexts: number; alreadyRepaid: number; toOptedOut: number } | null;
  events: { at: string; id: string; what: string }[];
  metrics: Record<string, number>;
  message: string;
}

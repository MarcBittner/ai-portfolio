export type HoldReason = "opted_out" | "repaid" | "duplicate_phone" | "weekly_cap" | "quiet_hours";
export type Phase = "queued" | "unconfirmed" | "done";
export type Delivery = "none" | "unknown" | "accepted";

export interface Row {
  id: string;
  phone: string;
  city: string;
  localTime: string;
  listedCents: number;
  /** Balance as it is now. Null until the first recheck, so the page does not give the answer away. */
  nowCents: number | null;
  textsThisWeek: number;
  verdict: { send: boolean; reason: HoldReason | null } | null;
  delivery: Delivery;
  why: string;
}

export interface Copy {
  template: string;
  preview: string;
  previewFor: string;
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
  counts: { listed: number; send: number; hold: number; wrongIfSentAsListed: number; amountCorrected: number; accepted: number; secondTexts: number };
  blindResend: { texts: number; secondTexts: number; alreadyRepaid: number; toOptedOut: number } | null;
  events: { at: string; id: string; what: string }[];
  metrics: Record<string, number>;
  message: string;
}

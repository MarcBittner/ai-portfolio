export type Currency = "USD" | "EUR" | "MYR" | "SGD" | "THB";
export const CURRENCIES: Currency[] = ["USD", "EUR", "MYR", "SGD", "THB"];

/** Units of currency per 1 USD. */
export const USD_RATE: Record<Currency, number> = { USD: 1, EUR: 0.92, MYR: 4.47, SGD: 1.34, THB: 35.2 };
export const FX_SPREAD = 0.006;

export interface Application {
  name: string;
  email: string;
  country: string;
  birthYear: number;
  docType: "passport" | "national-id" | "driving-licence";
  docExpiry: string;
  monthlyVolumeUsd: number;
}

export type Decision = "approve" | "review" | "reject";
export interface Assessment {
  score: number;
  decision: Decision;
  reasons: string[];
}

export interface Account {
  id: string;
  holder: string;
  balance: Record<Currency, number>;
  points: number;
  dailyLimitUsd: number;
}

export interface Payment {
  id: string;
  key: string;
  from: Currency;
  to: Currency;
  amountMinor: number;
  receivedMinor: number;
  rate: number;
  category: "general" | "travel" | "fx";
  status: "settled" | "held" | "rejected";
  points: number;
  note?: string;
}

export type CaseKind = "onboarding" | "payment";
export interface Case {
  id: string;
  kind: CaseKind;
  subject: string;
  reasons: string[];
  status: "open" | "approved" | "rejected";
  ref: string;
}

export interface AuditEntry {
  at: number;
  actor: string;
  event: string;
  detail: string;
}

export const toMinor = (v: number): number => Math.round(v * 100);
export const toUsdMinor = (minor: number, cur: Currency): number => Math.round(minor / USD_RATE[cur]);

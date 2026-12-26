import type { Bucket } from "./types";

export const money = (cents: number): string =>
  (cents < 0 ? "-$" : "$") +
  Math.abs(cents / 100).toLocaleString("en-US", { maximumFractionDigits: 0 });

export const exact = (cents: number): string =>
  (cents < 0 ? "-$" : "$") +
  Math.abs(cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const percent = (rate: number): string => `${Math.round(rate * 100)}%`;

export const clock = (minutes: number): string =>
  minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;

export const BUCKET_LABEL: Record<Bucket, string> = {
  deadline: "Window closing",
  workable: "Workable",
  negative: "Not worth the time",
  not_workable: "Not workable",
  expired: "Past the window",
};

export const daysLeft = (days: number): string =>
  days <= 0 ? `closed ${-days} d ago` : days === 1 ? "1 day left" : `${days} days left`;

/** The reason code as a biller reads it: CARC first, remark code after it. */
export const reasonCode = (carc: string, rarc: string): string => (rarc ? `${carc} ${rarc}` : carc);

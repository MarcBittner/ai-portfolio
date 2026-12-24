import type { Status } from "./types";

export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;
export const count = (n: number) => n.toLocaleString("en-US");
export const millis = (ms: number) => `${ms < 1 ? ms.toFixed(3) : ms.toFixed(1)} ms`;
export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });
export const LABEL: Record<Status, string> = {
  DUE: "Due today",
  PAID: "Paid",
  MOVED: "Moved to next payday",
  UNKNOWN: "Bank did not answer",
  NEEDS_PERSON: "Needs a person",
};

export const DAY_MS = 24 * 60 * 60 * 1000;

/** Billing period and quota year-month key, UTC. */
export function monthKey(d: Date): string {
  return d.toISOString().slice(0, 7);
}

export function addDays(d: Date, days: number): Date {
  return new Date(d.getTime() + days * DAY_MS);
}

export function addMinutes(d: Date, minutes: number): Date {
  return new Date(d.getTime() + minutes * 60 * 1000);
}

export function formatUsd(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

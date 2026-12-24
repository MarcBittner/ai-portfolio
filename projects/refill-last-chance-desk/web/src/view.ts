import type { Call, FillBar } from "./types";

const DAY = 86_400_000;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

// Dates are whole days. Reading them as UTC keeps every visitor's time zone out of the count.
export const at = (iso: string): Date => new Date(`${iso}T00:00:00Z`);
export const plus = (iso: string, days: number): string => new Date(at(iso).getTime() + days * DAY).toISOString().slice(0, 10);
export const between = (a: string, b: string): number => Math.round((at(b).getTime() - at(a).getTime()) / DAY);
export const short = (iso: string): string => `${at(iso).getUTCDate()} ${MONTHS[at(iso).getUTCMonth()]}`;
export const long = (iso: string): string => `${DAYS[at(iso).getUTCDay()]} ${short(iso)}`;
/** Never round a result up to a pass: 79.96 shows as 79.9. */
export const pct = (v: number): string => `${(Math.floor(v * 10 + 1e-6) / 10).toFixed(1)}%`;
export const many = (n: number, one: string, more = `${one}s`): string => `${n} ${n === 1 ? one : more}`;

/** Put bottles that overlap on separate lines. */
export function lanes(fills: FillBar[]): (FillBar & { lane: number; until: string })[] {
  const free: string[] = [];
  return fills.map((f) => {
    const until = plus(f.day, f.supply - 1);
    let lane = free.findIndex((d) => d < f.day);
    if (lane < 0) lane = free.length;
    free[lane] = until;
    return { ...f, lane, until };
  });
}

export interface Week { start: string; count: number }
/** Last safe refill days per week, Monday to Sunday, from this week to the last one with a deadline. */
export function weeks(calls: Call[], today: string): Week[] {
  const dates = calls.flatMap((c) => c.measures.map((m) => m.last_refill!));
  if (!dates.length) return [];
  const monday = plus(today, -((at(today).getUTCDay() + 6) % 7));
  const last = dates.reduce((a, b) => (a > b ? a : b));
  const out = Array.from({ length: Math.floor(between(monday, last) / 7) + 1 }, (_, i) => ({ start: plus(monday, 7 * i), count: 0 }));
  for (const d of dates) out[Math.floor(between(monday, d) / 7)].count++;
  return out;
}

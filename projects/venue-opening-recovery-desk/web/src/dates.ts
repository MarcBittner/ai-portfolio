import type { Day } from "./types";

const MS = 86_400_000;

export function day(iso: string): Day {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso.trim());
  if (!m) return NaN;
  const d = Date.UTC(+m[1], +m[2] - 1, +m[3]) / MS;
  return toIso(d) === iso.trim() ? d : NaN;
}

export const toIso = (d: Day): string => new Date(d * MS).toISOString().slice(0, 10);

const part = (d: Day, o: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", ...o }).format(new Date(d * MS));

export const short = (d: Day): string => part(d, { day: "numeric", month: "short" });
export const long = (d: Day): string => part(d, { weekday: "short", day: "numeric", month: "short", year: "numeric" });

export function money(n: number): string {
  const a = Math.round(Math.abs(n));
  const s = a >= 1000 ? `$${Math.round(a / 1000).toLocaleString("en-US")}k` : `$${a}`;
  return n < 0 ? `-${s}` : s;
}
export const days = (n: number): string => `${n} day${n === 1 ? "" : "s"}`;

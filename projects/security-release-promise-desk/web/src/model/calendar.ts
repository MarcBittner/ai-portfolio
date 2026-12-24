import type { Rules } from "./types";

export const HORIZON = 70;
const DAY = 86_400_000;

export function toDay(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`) / DAY;
}

export function toIso(day: number): string {
  return new Date(day * DAY).toISOString().slice(0, 10);
}

export function isDate(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const day = toDay(text);
  return Number.isFinite(day) && toIso(day) === text;
}

export function weekday(iso: string): number {
  return new Date(`${iso}T00:00:00Z`).getUTCDay();
}

export function isWorkday(iso: string, holidays: string[]): boolean {
  const w = weekday(iso);
  return w !== 0 && w !== 6 && !holidays.includes(iso);
}

export function mondayOf(iso: string): string {
  return toIso(toDay(iso) - ((weekday(iso) + 6) % 7));
}

const known = new WeakMap<Rules, string[]>();

/** The working days from today on. Day numbers everywhere are positions in this list. */
export function workdays(rules: Rules): string[] {
  const have = known.get(rules);
  if (have) return have;
  const days: string[] = [];
  for (let d = toDay(rules.today); days.length < HORIZON; d++) {
    const iso = toIso(d);
    if (isWorkday(iso, rules.holidays)) days.push(iso);
  }
  known.set(rules, days);
  return days;
}

/** The last working day on or before a date, or -1 when the date is before today. */
export function dayBy(days: string[], iso: string): number {
  let at = -1;
  while (at + 1 < days.length && days[at + 1] <= iso) at++;
  return at;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function short(iso: string): string {
  return `${Number(iso.slice(8))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
}

export function long(iso: string): string {
  const names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  return `${names[weekday(iso)]} ${short(iso)} ${iso.slice(0, 4)}`;
}

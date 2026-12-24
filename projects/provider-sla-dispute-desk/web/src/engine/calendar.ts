import type { ServiceCalendar } from "./types";

const MINUTE = 60_000;
const DAY = 86_400_000;

const formatters = new Map<string, Intl.DateTimeFormat>();
function formatter(tz: string): Intl.DateTimeFormat {
  let f = formatters.get(tz);
  if (!f) {
    f = new Intl.DateTimeFormat("en-US", {
      timeZone: tz,
      hourCycle: "h23",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    formatters.set(tz, f);
  }
  return f;
}

function wallClock(tz: string, at: number): number {
  const p: Record<string, number> = {};
  for (const part of formatter(tz).formatToParts(at)) if (part.type !== "literal") p[part.type] = Number(part.value);
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
}

export function localDate(tz: string, at: number): string {
  return new Date(wallClock(tz, at)).toISOString().slice(0, 10);
}

/** A real date in this century. Others would count days for seconds, or not at all. */
export function usableDate(v: unknown): v is string {
  if (typeof v !== "string" || !/^20\d{2}-\d{2}-\d{2}$/.test(v)) return false;
  const at = Date.parse(v + "T00:00:00Z");
  return !Number.isNaN(at) && new Date(at).toISOString().slice(0, 10) === v;
}

/** UTC time of a local date plus minutes after midnight, right on both sides of a clock change. */
export function localToUtc(tz: string, date: string, minute: number): number {
  const wall = Date.parse(date + "T00:00:00Z") + minute * MINUTE;
  const first = wall - (wallClock(tz, wall) - wall);
  return wall - (wallClock(tz, first) - first);
}

export function nextDate(date: string, days = 1): string {
  return new Date(Date.parse(date + "T00:00:00Z") + days * DAY).toISOString().slice(0, 10);
}

export function isBusinessDay(cal: ServiceCalendar, date: string): boolean {
  return cal.days.includes(new Date(date + "T00:00:00Z").getUTCDay()) && !cal.holidays.has(date);
}

export function addBusinessDays(cal: ServiceCalendar, date: string, count: number): string {
  let d = date;
  for (let left = count; left > 0; ) {
    d = nextDate(d);
    if (isBusinessDay(cal, d)) left--;
  }
  return d;
}

/** Business days after `from`, up to and including `to`. */
export function businessDaysBetween(cal: ServiceCalendar, from: string, to: string): number {
  let n = 0;
  for (let d = nextDate(from); d <= to; d = nextDate(d)) if (isBusinessDay(cal, d)) n++;
  return n;
}

const windows = new WeakMap<ServiceCalendar, Map<string, [number, number] | null>>();
function window(cal: ServiceCalendar, date: string): [number, number] | null {
  let byDate = windows.get(cal);
  if (!byDate) windows.set(cal, (byDate = new Map()));
  let w = byDate.get(date);
  if (w === undefined) {
    w = isBusinessDay(cal, date)
      ? [localToUtc(cal.timezone, date, cal.fromMinute), localToUtc(cal.timezone, date, cal.toMinute)]
      : null;
    byDate.set(date, w);
  }
  return w;
}

/** The parts of [from, to] inside service hours; all of it when the calendar is null (24x7). */
export function openIntervals(cal: ServiceCalendar | null, from: number, to: number): [number, number][] {
  if (to <= from) return [];
  if (!cal) return [[from, to]];
  const out: [number, number][] = [];
  const last = localDate(cal.timezone, to);
  for (let d = localDate(cal.timezone, from); d <= last; d = nextDate(d)) {
    const w = window(cal, d);
    if (!w) continue;
    const a = Math.max(from, w[0]);
    const b = Math.min(to, w[1]);
    if (b > a) out.push([a, b]);
  }
  return out;
}

export function openMinutes(cal: ServiceCalendar | null, from: number, to: number): number {
  return openIntervals(cal, from, to).reduce((sum, [a, b]) => sum + (b - a), 0) / MINUTE;
}

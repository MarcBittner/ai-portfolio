export const MINUTE = 60_000;
export const HOUR = 60 * MINUTE;
export const DAY = 24 * HOUR;

const formats = new Map<string, Intl.DateTimeFormat>();
const offsets = new Map<string, number>();

/** Minutes that a zone's wall clock is ahead of UTC at an instant. */
export function offset(utc: number, zone: string): number {
  // Zones change their clocks on a quarter hour, so one answer holds for the quarter.
  const quarter = Math.floor(utc / (15 * MINUTE));
  const key = `${zone}|${quarter}`;
  const known = offsets.get(key);
  if (known !== undefined) return known;
  let format = formats.get(zone);
  if (!format) {
    format = new Intl.DateTimeFormat("en-US", {
      timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric",
    });
    formats.set(zone, format);
  }
  const at = quarter * 15 * MINUTE;
  const part: Record<string, number> = {};
  for (const p of format.formatToParts(at)) if (p.type !== "literal") part[p.type] = Number(p.value);
  const value = (Date.UTC(part.year, part.month - 1, part.day, part.hour, part.minute) - at) / MINUTE;
  if (offsets.size > 50_000) offsets.clear();
  offsets.set(key, value);
  return value;
}

/** The instant at which a zone's wall clock shows `minutes` after midnight of `date`. */
export function toUtc(date: string, minutes: number, zone: string): number {
  const wall = Date.parse(`${date}T00:00:00Z`) + minutes * MINUTE;
  const guess = wall - offset(wall, zone) * MINUTE;
  return wall - offset(guess, zone) * MINUTE;
}

/** The wall clock of a zone, as a UTC-based number that can be read with the UTC getters. */
export const wallClock = (utc: number, zone: string) => utc + offset(utc, zone) * MINUTE;

export const isoDate = (n: number) => new Date(n).toISOString().slice(0, 10);

export const addDays = (date: string, days: number) => isoDate(Date.parse(`${date}T00:00:00Z`) + days * DAY);

export const daysBetween = (a: string, b: string) => Math.round((Date.parse(`${b}T00:00:00Z`) - Date.parse(`${a}T00:00:00Z`)) / DAY);

/** Monday of the week that holds a date. */
export function mondayOf(date: string): string {
  const day = new Date(`${date}T00:00:00Z`).getUTCDay();
  return addDays(date, -((day + 6) % 7));
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function sayDate(date: string, year = false): string {
  const [y, m, d] = date.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}${year ? ` ${y}` : ""}`;
}

export function clock(minutes: number): string {
  const m = ((Math.round(minutes) % 1440) + 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

export const PLACES: Record<string, string> = {
  "San Juan": "America/Puerto_Rico",
  "St. Thomas": "America/St_Thomas",
  "New York": "America/New_York",
  Chicago: "America/Chicago",
  Denver: "America/Denver",
  Phoenix: "America/Phoenix",
  "Los Angeles": "America/Los_Angeles",
  Anchorage: "America/Anchorage",
  Honolulu: "Pacific/Honolulu",
  "Pago Pago": "Pacific/Pago_Pago",
  Guam: "Pacific/Guam",
};

const DAY = 86_400_000;
const WORKDAY = 8;

export const addWeeks = (monday: string, weeks: number) =>
  new Date(Date.parse(`${monday}T00:00:00Z`) + weeks * 7 * DAY).toISOString().slice(0, 10);

export function parseDate(text: string): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return null;
  const ms = Date.parse(`${text}T00:00:00Z`);
  return Number.isNaN(ms) || new Date(ms).toISOString().slice(0, 10) !== text ? null : ms;
}

/** The week of the plan a date falls in; week 0 begins on the plan's Monday. */
export const weekOf = (monday: string, date: number) =>
  Math.floor((date - Date.parse(`${monday}T00:00:00Z`)) / (7 * DAY));

const pretty = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
export const showDate = (iso: string) => pretty.format(new Date(`${iso}T00:00:00Z`));
export const mondayOf = (monday: string, week: number) => showDate(addWeeks(monday, week));
export const fridayIso = (monday: string, week: number) =>
  new Date(Date.parse(`${addWeeks(monday, week)}T00:00:00Z`) + 4 * DAY).toISOString().slice(0, 10);
export const fridayOf = (monday: string, week: number) => showDate(fridayIso(monday, week));

const offsets = new Map<string, number>();
const clocks = new Map<string, Intl.DateTimeFormat>();

function utcOffset(place: string, iso: string): number {
  const key = `${place}|${iso}`;
  const known = offsets.get(key);
  if (known !== undefined) return known;
  let clock = clocks.get(place);
  if (!clock) {
    clock = new Intl.DateTimeFormat("en-US", {
      timeZone: PLACES[place], hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric",
    });
    clocks.set(place, clock);
  }
  const noon = Date.parse(`${iso}T12:00:00Z`);
  const p = Object.fromEntries(clock.formatToParts(noon).map((x) => [x.type, Number(x.value)]));
  const offset = (Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - noon) / 3_600_000;
  offsets.set(key, offset);
  return offset;
}

/** Hours two people share when both work 9 to 5 where they live, on that day. */
export function sharedHours(a: string, b: string, iso: string): number {
  const apart = Math.abs(utcOffset(a, iso) - utcOffset(b, iso));
  return Math.max(0, WORKDAY - Math.min(apart, 24 - apart));
}

const spans = new Map<string, number[]>();

/** The fewest hours a pair shares in any week from `week` on, for `weeks` weeks. */
export function fewestSharedHours(a: string, b: string, monday: string, week: number, weeks: number): number {
  const key = `${a}|${b}|${monday}|${weeks}`;
  let known = spans.get(key);
  if (!known) spans.set(key, (known = []));
  let least = known[week];
  if (least === undefined) {
    least = 24;
    for (let w = week; w < week + weeks; w++) least = Math.min(least, sharedHours(a, b, addWeeks(monday, w)));
    known[week] = least;
  }
  return least;
}

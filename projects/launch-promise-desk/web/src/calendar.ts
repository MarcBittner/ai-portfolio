const DAY = 86400000;
const utc = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);

export const isDate = (s: unknown): s is string =>
  typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(utc(s)) && iso(utc(s)) === s;

/** 0 = Monday ... 6 = Sunday */
export const weekday = (date: string) => (new Date(utc(date)).getUTCDay() + 6) % 7;

/** The first weekday on or after a date, so a plan opened on a Sunday starts on Monday. */
export const planStart = (date: string) => (weekday(date) > 4 ? iso(utc(date) + (7 - weekday(date)) * DAY) : date);

/** Date of the nth weekday after `start`, which is itself a weekday (day 0). */
export function dateOf(start: string, day: number): string {
  const total = weekday(start) + day;
  return iso(utc(start) + (Math.floor(total / 5) * 7 + (((total % 5) + 5) % 5) - weekday(start)) * DAY);
}

/** Weekdays from `start` to `date`. A deadline on a weekend counts as Friday, a delivery as Monday. */
export function dayOf(start: string, date: string, weekend: "previous" | "next" = "previous"): number {
  const wd = weekday(date);
  const monday = Math.round((utc(date) - wd * DAY - (utc(start) - weekday(start) * DAY)) / (7 * DAY));
  const inWeek = wd < 5 ? wd : weekend === "previous" ? 4 : 5;
  return monday * 5 + inWeek - weekday(start);
}

export const mondayOf = (d: Date) => {
  const local = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return weekday(local) > 4 ? planStart(local) : iso(utc(local) - weekday(local) * DAY);
};

export const showDate = (s: string) =>
  new Date(utc(s)).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

const DAY = 86_400_000;
const at = (iso: string) => new Date(`${iso}T00:00:00Z`);
const iso = (d: Date) => d.toISOString().slice(0, 10);
const weekend = (d: Date) => d.getUTCDay() % 6 === 0;

export function isDate(s: string): boolean {
  if (!/^20\d\d-\d\d-\d\d$/.test(s)) return false;
  const d = at(s);
  return !Number.isNaN(d.getTime()) && iso(d) === s;
}

export function addWorkingDays(from: string, days: number): string {
  const d = at(from);
  for (let left = days; left > 0; ) {
    d.setTime(d.getTime() + DAY);
    if (!weekend(d)) left--;
  }
  return iso(d);
}

/** Working days after `a`, up to and including `b`. Negative when b is before a. */
export function workingDaysBetween(a: string, b: string): number {
  if (b < a) return -workingDaysBetween(b, a);
  let n = 0;
  for (const d = at(a); iso(d) < b; ) {
    d.setTime(d.getTime() + DAY);
    if (!weekend(d)) n++;
  }
  return n;
}

export const sayDate = (s: string) => at(s).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
export const sayDay = (s: string) => at(s).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });

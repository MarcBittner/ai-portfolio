/** Dates are plain YYYY-MM-DD text. Arithmetic uses whole UTC days, so no time zone can move a deadline. */
const DAY = 86_400_000;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const toDay = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY;
export const fromDay = (d: number) => new Date(d * DAY).toISOString().slice(0, 10);
export const addDays = (iso: string, n: number) => fromDay(toDay(iso) + n);
/** Days from a to b, counting both. */
export const spanDays = (a: string, b: string) => toDay(b) - toDay(a) + 1;

export function isDate(s: string): boolean {
  if (!/^(19|20)\d\d-\d\d-\d\d$/.test(s)) return false;
  const d = toDay(s);
  return Number.isFinite(d) && fromDay(d) === s;
}

export function show(iso: string): string {
  if (!isDate(iso)) return iso || "no date";
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}
export const monthName = (m: number) => MONTHS[m - 1];

/** Monday to Friday days after `from`, up to and including `to`. Public holidays are not known here. */
export function workdaysBetween(from: string, to: string): number {
  const a = toDay(from), b = toDay(to);
  if (b <= a) return 0;
  const weeks = Math.floor((b - a) / 7);
  let n = weeks * 5;
  for (let d = a + weeks * 7 + 1; d <= b; d++) {
    const w = (((d + 4) % 7) + 7) % 7; // day 0 was a Thursday
    if (w !== 0 && w !== 6) n++;
  }
  return n;
}

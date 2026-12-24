const DAY = 86_400_000;
const at = (iso: string) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`);
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
const works = (t: number) => { const d = new Date(t).getUTCDay(); return d !== 0 && d !== 6; };

export const isDate = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(at(s)) && iso(at(s)) === s;
export const isStamp = (s: string) =>
  isDate(s.slice(0, 10)) && (s.length === 10 || /^ ([01]\d|2[0-3]):[0-5]\d$/.test(s.slice(10)));
export const isWorkday = (s: string) => works(at(s));

/** Working days from `from` up to, not including, `to`. */
export function workdays(from: string, to: string): number {
  let n = 0;
  for (let t = at(from); t < at(to); t += DAY) if (works(t)) n++;
  return n;
}
/** The working day after `n` full working days, counted from `from`. */
export function dayAfter(from: string, n: number): string {
  let t = at(from);
  for (;;) {
    if (works(t)) { if (n === 0) return iso(t); n--; }
    t += DAY;
  }
}
export const show = (s: string) =>
  new Date(at(s)).toLocaleDateString("en-US", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
/** A stamp without a time cannot show that it came later on the same day. */
export function isAfter(a: string, b: string): boolean {
  const n = Math.min(a.length, b.length);
  return a.slice(0, n) > b.slice(0, n);
}

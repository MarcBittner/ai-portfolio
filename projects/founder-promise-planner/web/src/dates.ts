const DAY = 86400000;
const parse = (iso: string) => new Date(iso + "T00:00:00Z").getTime();
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
const works = (t: number) => ![0, 6].includes(new Date(t).getUTCDay());

export const isDate = (s: unknown): s is string =>
  typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(parse(s)) && iso(parse(s)) === s;

/** Working days from `from` to `to`, both included. 0 when `to` is earlier. */
export function workdays(from: string, to: string): number {
  const a = parse(from), b = parse(to);
  if (b < a) return 0;
  const total = Math.round((b - a) / DAY) + 1;
  let n = Math.floor(total / 7) * 5;
  for (let i = 0; i < total % 7; i++) if (works(a + i * DAY)) n++;
  return n;
}

/** The n-th working day counted from `from`, which is number 1 when it is a working day. */
export function addWorkdays(from: string, n: number): string {
  let t = parse(from);
  while (!works(t)) t += DAY;
  for (let left = Math.max(1, n) - 1; left > 0; ) {
    t += DAY;
    if (works(t)) left--;
  }
  return iso(t);
}

/** The Monday after the first working week. A plan that starts on a weekend starts to work on the Monday that follows. */
export const nextMonday = (from: string) => {
  let t = parse(addWorkdays(from, 1)) + DAY;
  while (new Date(t).getUTCDay() !== 1) t += DAY;
  return iso(t);
};

/** Working days from `from` to the end of its week. */
export const weekDays = (from: string) => workdays(from, nextMonday(from)) - 1;

export const show = (d: string, year = false) =>
  new Date(parse(d)).toLocaleDateString("en-GB",
    { timeZone: "UTC", weekday: "short", day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}) }).replace(",", "");

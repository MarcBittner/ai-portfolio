/** Times are wall-clock times kept as UTC milliseconds, because most of these exports carry no time zone. */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const MIN = 60_000, DAY = 86_400_000;

export const now = () => wall(Date.now());
export const wall = (ms: number) => ms - new Date(ms).getTimezoneOffset() * MIN;

export function parseWhen(text: string, dateOnly: "start" | "end" = "start"): number | null {
  const s = text.trim();
  if (/^\d{4}-\d\d-\d\dT.*(Z|[+-]\d\d:?\d\d)$/.test(s)) {
    const ms = Date.parse(s);
    return Number.isNaN(ms) ? null : wall(ms);
  }
  const iso = /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ]+(.*))?$/.exec(s);
  const us = iso ? null : /^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:,?\s+(.*))?$/.exec(s);
  if (!iso && !us) return null;
  const [y, m, d, rest] = iso ? [+iso[1], +iso[2], +iso[3], iso[4]] : [+us![3], +us![1], +us![2], us![4]];
  const day = new Date(Date.UTC(y, m - 1, d));
  if (day.getUTCMonth() !== m - 1 || day.getUTCDate() !== d) return null;
  if (!rest) return day.getTime() + (dateOnly === "end" ? DAY - MIN : 0);
  const t = /^(\d{1,2}):(\d\d)(?::(\d\d)(?:\.\d+)?)?\s*([AP]M)?$/i.exec(rest.trim());
  if (!t) return null;
  const hour = t[4] ? (+t[1] % 12) + (/p/i.test(t[4]) ? 12 : 0) : +t[1];
  if (hour > 23 || +t[2] > 59) return null;
  return day.getTime() + hour * 60 * MIN + +t[2] * MIN + +(t[3] ?? 0) * 1000;
}

const two = (n: number) => String(n).padStart(2, "0");
export const showDay = (ms: number) => { const d = new Date(ms); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };
export const showShort = (ms: number) => { const d = new Date(ms); return `${showDay(ms)} ${two(d.getUTCHours())}:${two(d.getUTCMinutes())}`; };
export const show = (ms: number) => { const d = new Date(ms); return `${showDay(ms)} ${d.getUTCFullYear()} ${two(d.getUTCHours())}:${two(d.getUTCMinutes())}`; };
/** The value format of a datetime-local input, also used when writing dates into exports. */
export const stamp = (ms: number) => new Date(ms).toISOString().slice(0, 16);
export function span(ms: number): string {
  const h = Math.floor(ms / 3_600_000), d = Math.floor(h / 24);
  if (d >= 1) return `${d} day${d === 1 ? "" : "s"}`;
  return `${h} hour${h === 1 ? "" : "s"}`;
}

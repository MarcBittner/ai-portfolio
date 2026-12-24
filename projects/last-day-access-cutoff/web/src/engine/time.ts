const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Wall-clock times are handled as UTC so that the visitor's own time zone never shifts them. */
export function parseLocal(s: string): number | null {
  const m = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)(?::\d\d)?$/.exec(s.trim());
  if (!m) return null;
  const [y, mo, d, h, mi] = m.slice(1).map(Number);
  const t = Date.UTC(y, mo - 1, d, h, mi);
  const back = new Date(t);
  return back.getUTCMonth() === mo - 1 && back.getUTCDate() === d && h < 24 && mi < 60 ? t : null;
}

export const toLocal = (ms: number) => new Date(ms).toISOString().slice(0, 16);

export function clock(leaves: number, minutes: number): string {
  const d = new Date(leaves + minutes * 60000);
  const h = d.getUTCHours();
  const time = `${h % 12 || 12}:${String(d.getUTCMinutes()).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
  if (toLocal(leaves).slice(0, 10) === d.toISOString().slice(0, 10)) return time;
  return `${DAYS[d.getUTCDay()]}, ${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}, ${time}`;
}

export const fullDate = (ms: number) => {
  const d = new Date(ms);
  return `${DAYS[d.getUTCDay()]}, ${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
};

export function span(minutes: number): string {
  const part = (n: number, unit: string) => (n ? `${n} ${unit}` : "");
  const m = Math.round(minutes);
  if (m < 60) return `${m} min`;
  if (m < 1440) return `${Math.floor(m / 60)} h ${part(m % 60, "min")}`.trim();
  const days = Math.floor(m / 1440);
  return `${days} ${days === 1 ? "day" : "days"} ${part(Math.floor((m % 1440) / 60), "h")}`.trim();
}

/** 5 pm on the coming Friday, today included until then. */
export function nextFriday(now: Date): string {
  const d = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate(), 17));
  const wait = (5 - d.getUTCDay() + 7) % 7 || (now.getHours() >= 17 ? 7 : 0);
  return toLocal(d.getTime() + wait * 86400000);
}

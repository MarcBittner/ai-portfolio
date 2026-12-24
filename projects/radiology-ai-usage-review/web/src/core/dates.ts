const DAY = 1440;

/** Reads 2026-11-02 09:00[:30], the same with a T, and 02/11/2026 09:00 (day first). No time zone is applied. */
export function minutes(text: string): number | null {
  const s = text.trim();
  const iso = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?$/.exec(s);
  const uk = /^(\d\d?)\/(\d\d?)\/(\d{4}) (\d\d?):(\d\d)(?::(\d\d))?$/.exec(s);
  const p = iso ? [iso[1], iso[2], iso[3], iso[4], iso[5], iso[6]] : uk ? [uk[3], uk[2], uk[1], uk[4], uk[5], uk[6]] : null;
  if (!p) return null;
  const [y, m, d, h, min, sec] = p.map((v) => Number(v ?? 0));
  const t = Date.UTC(y, m - 1, d, h, min, sec);
  const back = new Date(t);
  if (back.getUTCFullYear() !== y || back.getUTCMonth() !== m - 1 || back.getUTCDate() !== d || h > 23 || min > 59 || sec > 59) return null;
  return t / 60000;
}

export const dayOf = (min: number) => Math.floor(min / DAY);
export const dayFromInput = (value: string) => {
  const m = minutes(`${value} 00:00`);
  return m === null ? null : dayOf(m);
};
export const inputFromDay = (day: number) => new Date(day * 86400000).toISOString().slice(0, 10);
export const stamp = (min: number) => new Date(min * 60000).toISOString().slice(0, 16).replace("T", " ");

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];
export function longDate(day: number): string {
  const d = new Date(day * 86400000);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

/** Monday to Friday, 08:00 to 17:59. */
export function hoursBand(min: number): string {
  const d = new Date(min * 60000);
  const weekday = d.getUTCDay() % 6 !== 0;
  return weekday && d.getUTCHours() >= 8 && d.getUTCHours() < 18 ? "Weekday 08 to 18" : "Nights and weekends";
}

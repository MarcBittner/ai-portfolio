export type Json = Record<string, unknown>;

export const isObject = (x: unknown): x is Json => typeof x === "object" && x !== null && !Array.isArray(x);
export const str = (x: unknown): string | null => (typeof x === "string" && x !== "" ? x : typeof x === "number" ? String(x) : null);

/** Whole cents with a sign, read from the digits so no float arithmetic touches money. Null when it is not an amount. */
export function cents(x: unknown): number | null {
  const m = /^([+-]?)(\d{1,11})(?:\.(\d{1,2})0*)?$/.exec(str(x)?.trim() ?? "");
  if (!m) return null;
  const value = Number(m[2]) * 100 + Number((m[3] ?? "").padEnd(2, "0"));
  return m[1] === "-" && value !== 0 ? -value : value;
}

function real(year: number, month: number, day: number): string | null {
  const d = new Date(Date.UTC(year, month - 1, day));
  return d.getUTCMonth() === month - 1 && d.getUTCDate() === day && year > 1970 && year < 2200 ? d.toISOString().slice(0, 10) : null;
}

/** The calendar date as written. Turning midnight UTC into local time would move it to the day before. */
export function writtenDate(x: unknown): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:$|T)/.exec(str(x) ?? "");
  return m ? real(Number(m[1]), Number(m[2]), Number(m[3])) : null;
}

export function epochDate(x: unknown): string | null {
  if (typeof x !== "number" || !Number.isInteger(x) || x <= 0 || x > 7_000_000_000) return null;
  return new Date(x * 1000).toISOString().slice(0, 10);
}

export const dayNumber = (date: string): number => Date.parse(`${date}T00:00:00Z`) / 86_400_000;
export const addDays = (date: string, n: number): string => new Date((dayNumber(date) + n) * 86_400_000).toISOString().slice(0, 10);
export const lastDigits = (x: unknown): string | null => /(\d{3,4})\D*$/.exec(str(x) ?? "")?.[1] ?? null;

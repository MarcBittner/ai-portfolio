import { DAYS } from "./types";

export const hhmm = (slot: number) => `${String(Math.floor(slot / 2)).padStart(2, "0")}:${slot % 2 ? "30" : "00"}`;

/** "on Mon, Tue", or "every day" when all seven are meant. */
export const on = (days: number[]) => (days.length === 7 ? "every day" : "on " + days.map((d) => DAYS[d]).join(", "));

/** Reads "7:00" or "07:30"; null when it is not a full or half hour. 24:00 is midnight at the end of the day. */
export function parseTime(text: string): number | null {
  const m = /^(\d{1,2}):(00|30)$/.exec(text.trim());
  if (!m) return null;
  const slot = Number(m[1]) * 2 + (m[2] === "30" ? 1 : 0);
  return slot <= 48 ? slot : null;
}

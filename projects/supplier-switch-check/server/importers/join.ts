import { dayNumber } from "./fields.js";
import type { CanonicalRecord } from "./types.js";

export const JOIN_DAYS = 5;

/**
 * Pending records that came back as posted under a new id: same account, direction and cents, posted up to five days later.
 * One posted record takes one pending record, so two equal purchases stay two. Returns pending ref to posted ref.
 */
export function joinPending(records: CanonicalRecord[]): Map<number, number> {
  const joined = new Map<number, number>();
  for (const group of Map.groupBy(records, (r) => `${r.account}|${r.direction}|${r.cents}`).values()) {
    const byDay = (status: string) => group.filter((r) => r.status === status).sort((a, b) => a.date.localeCompare(b.date) || a.ref - b.ref);
    const posted = byDay("posted");
    // Every pending record has a window of the same length, so taking the earliest open partner in date order joins the most.
    for (const p of byDay("pending")) {
      const i = posted.findIndex((q) => { const gap = dayNumber(q.date) - dayNumber(p.date); return gap >= 0 && gap <= JOIN_DAYS; });
      if (i >= 0) joined.set(p.ref, posted.splice(i, 1)[0]!.ref);
    }
  }
  return joined;
}

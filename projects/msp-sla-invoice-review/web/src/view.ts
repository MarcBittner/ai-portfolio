import type { Outcome, Result, Segment, Ticket, Work } from "./types";

export const money = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD" });
export const percent = (n: number | null) => (n === null ? "no result" : `${n}%`);

export function span(minutes: number): string {
  const h = Math.floor(minutes / 60), m = minutes % 60;
  if (!h) return `${m} min`;
  return m ? `${h} h ${m} min` : `${h} h`;
}

export const NAMES: Record<string, string> = {
  met: "Met", missed: "Missed", excluded: "Left out", pending: "Not due yet", other_month: "Another month", "": "No result",
};

/** The half of a ticket that explains why it is on the list. */
export function telling(t: Ticket): { name: string; part: Outcome } {
  const response = t.resolution.result !== "missed" && t.response.result !== t.response.reported
    && t.resolution.result === t.resolution.reported;
  return response ? { name: "First response", part: t.response } : { name: "Resolution", part: t.resolution };
}

/** Where the target runs out on the strip, 0 to 100, or null when it does not. */
export function runsOutAt(segments: Segment[], target: number): number | null {
  const total = segments.reduce((n, s) => n + s.minutes, 0);
  let used = 0, passed = 0;
  for (const s of segments) {
    if (s.runs && used + s.minutes > target) return (100 * (passed + target - used)) / total;
    if (s.runs) used += s.minutes;
    passed += s.minutes;
  }
  return null;
}

/** What one decision did, in a sentence. */
export function change(a: Result, b: Result): string {
  const x = a.decision, y = b.decision, parts: string[] = [];
  for (const t of a.tickets) {
    const now = b.tickets.find((n) => n.ticket === t.ticket);
    if (now && now.resolution.result !== t.resolution.result) parts.push(`Ticket ${t.ticket} is now ${NAMES[now.resolution.result].toLowerCase()}.`);
    else if (now && now.response.result !== t.response.result) parts.push(`The first response on ${t.ticket} is now ${NAMES[now.response.result].toLowerCase()}.`);
  }
  const listed = parts.length > 2 ? [`${parts.length} tickets changed.`] : parts;
  if (x.rate !== y.rate) listed.push(`Service level ${percent(x.rate)} to ${percent(y.rate)}.`);
  if (x.credit !== y.credit) listed.push(`Service credit ${money(x.credit)} to ${money(y.credit)}.`);
  if (x.pay_now !== y.pay_now) listed.push(`Pay now ${money(x.pay_now)} to ${money(y.pay_now)}.`);
  if (x.headline !== y.headline) listed.push(`Contract: ${y.headline}.`);
  return listed.length ? listed.join(" ") : "Recalculated. The advice did not change.";
}

/** Left edge of the service level scale: room under the lowest tier and under the measured rate. */
export function scaleFrom(values: number[]): number {
  return Math.max(0, Math.floor((Math.min(...values) - 3) / 5) * 5);
}

/** Whether the contract has the parts the Contract tab draws. A pasted file may be any JSON at all. */
export function readable({ contract: c, review: r }: Work): boolean {
  return typeof r?.period === "string" && typeof c?.support_start === "string" && typeof c.support_end === "string"
    && Array.isArray(c.history) && c.history.every((h) => typeof h?.month === "string")
    && Array.isArray(c.credit_tiers) && c.credit_tiers.every(Boolean)
    && !!c.targets && typeof c.targets === "object" && Object.values(c.targets).every(Boolean);
}

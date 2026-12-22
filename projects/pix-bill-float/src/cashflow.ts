import type { Business } from "./business.js";
import { salesOn } from "./credit.js";

export interface FlowDay { day: number; withoutCents: number; withCents: number }

/** Projected balance if the bill is paid from cash today, versus on credit repaid on the due day. */
export function project(b: Business, today: number, balanceCents: number, billCents: number, totalCents: number, days: number, horizon = 14): FlowDay[] {
  let without = balanceCents - billCents;
  let withCredit = balanceCents;
  const out: FlowDay[] = [{ day: today, withoutCents: without, withCents: withCredit }];
  for (let d = today + 1; d <= today + horizon; d++) {
    const net = salesOn(b, d) - b.obligations.filter((o) => o.day === d).reduce((a, o) => a + o.cents, 0) - Math.round(salesOn(b, d) * 0.55);
    without += net;
    withCredit += net - (d === today + days ? totalCents : 0);
    out.push({ day: d, withoutCents: without, withCents: withCredit });
  }
  return out;
}

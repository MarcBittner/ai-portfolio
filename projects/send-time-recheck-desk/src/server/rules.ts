import type { HoldReason } from "../shared/types.js";

export interface Member {
  id: string;
  phone: string;
  city: string;
  zone: string;
  balanceCents: number;
  optedOut: boolean;
  textsThisWeek: number;
}

export interface Verdict {
  send: boolean;
  reason: HoldReason | null;
  detail: string;
  amountCents: number;
}

export const WEEKLY_CAP = 3;
export const OPEN_HOUR = 8;
export const CLOSE_HOUR = 21;

export const clock = (at: Date, zone: string) =>
  new Intl.DateTimeFormat("en-US", { timeZone: zone, hour: "numeric", minute: "2-digit" }).format(at);

const localHour = (at: Date, zone: string) =>
  Number(new Intl.DateTimeFormat("en-US", { timeZone: zone, hour: "2-digit", hourCycle: "h23" }).format(at));

/** One verdict per member, in list order, from the state as it is at `now`. */
export function plan(members: Member[], now: Date): Verdict[] {
  // Consent belongs to the phone, so a STOP on one profile covers every profile that shares it.
  const stopped = new Set(members.filter((m) => m.optedOut).map((m) => m.phone));
  const taken = new Map<string, string>();
  return members.map((m) => {
    const hold = (reason: HoldReason, detail: string): Verdict =>
      ({ send: false, reason, detail, amountCents: m.balanceCents });
    if (stopped.has(m.phone)) return hold("opted_out", "Replied STOP");
    if (m.balanceCents <= 0) return hold("repaid", "Already repaid");
    const first = taken.get(m.phone);
    if (first) return hold("duplicate_phone", `Same phone as ${first}`);
    if (m.textsThisWeek >= WEEKLY_CAP) return hold("weekly_cap", `Already had ${m.textsThisWeek} texts in 7 days`);
    const hour = localHour(now, m.zone);
    if (hour < OPEN_HOUR || hour >= CLOSE_HOUR) {
      return hold("quiet_hours", `Quiet hours: too ${hour < OPEN_HOUR ? "early" : "late"} in ${m.city}`);
    }
    taken.set(m.phone, m.id);
    return { send: true, reason: null, detail: "Owes, and may be texted now", amountCents: m.balanceCents };
  });
}

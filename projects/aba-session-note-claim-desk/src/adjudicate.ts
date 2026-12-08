import { ALLOWED, CODE_INFO, CODES } from "./data";
import { Adjudication, Client, Code, CodeTotal, Coded, Cred } from "./types";

/** 8-minute rule: a code's minutes for the day are summed, then 15 minutes per unit, a remainder of 8 or more is one more unit. */
export const unitsFor = (minutes: number): number => Math.floor(minutes / 15) + (minutes % 15 >= 8 ? 1 : 0);

const toMin = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3));

export function findOverlaps(segs: { start: string; end: string }[]): [number, number][] {
  const out: [number, number][] = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    if (toMin(segs[i].start) < toMin(segs[j].end) && toMin(segs[j].start) < toMin(segs[i].end)) out.push([i, j]);
  }
  return out;
}

/** Integer units and cents. authorized + denied always equals units, and used never passes the authorized limit. */
export function adjudicate(client: Client, cred: Cred, segs: Coded[]): Adjudication {
  const minutes: Record<Code, number> = { "97153": 0, "97155": 0, "97156": 0, "97151": 0 };
  const segments = segs.map((s) => {
    if (s.code === null) return { ...s, minutesBilled: 0, note: "not coded yet: not billed" };
    if (s.code === "NONE") return { ...s, minutesBilled: 0, note: "not billable time" };
    minutes[s.code] += s.minutes;
    return { ...s, minutesBilled: s.minutes, note: "counted toward " + s.code };
  });
  const totals: CodeTotal[] = [];
  for (const code of CODES) {
    if (minutes[code] === 0) continue;
    const units = unitsFor(minutes[code]);
    const rate = CODE_INFO[code].rateCents;
    const left = Math.max(0, client.limits[code] - client.used[code]);
    let authorized = 0;
    let reason = "within the authorization";
    if (!ALLOWED[cred].includes(code)) reason = `a ${cred} cannot bill ${code}`;
    else if (client.limits[code] === 0) reason = `no ${code} units are authorized for this child`;
    else {
      authorized = Math.min(units, left);
      if (authorized < units) reason = `only ${left} authorized unit${left === 1 ? "" : "s"} left in this period`;
    }
    totals.push({ code, minutes: minutes[code], units, authorized, denied: units - authorized, amountCents: authorized * rate, deniedCents: (units - authorized) * rate, reason });
  }
  const sum = (k: "authorized" | "denied" | "amountCents" | "deniedCents") => totals.reduce((a, t) => a + t[k], 0);
  return {
    segments, totals, authorizedUnits: sum("authorized"), deniedUnits: sum("denied"), amountCents: sum("amountCents"), deniedCents: sum("deniedCents"),
    overlaps: findOverlaps(segs), unbilledMinutes: segments.reduce((a, s) => a + (s.minutesBilled === 0 ? s.minutes : 0), 0),
  };
}

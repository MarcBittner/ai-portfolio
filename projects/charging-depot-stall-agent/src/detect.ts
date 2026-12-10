import type { Charger } from "./fleet.ts";

export type AlertKind = "offline" | "fault" | "stalled" | "will-miss-departure";

export const STALL_MIN = 10;
export const OFFLINE_MIN = 15;

export interface Alert {
  id: string;
  chargerId: string;
  site: string;
  kind: AlertKind;
  reason: string;
}

export function projectedSoc(c: Charger, clock: number): number {
  const s = c.session!;
  const hours = Math.max(0, s.departureMin - clock) / 60;
  return Math.min(s.targetSoc, Math.round((s.soc + (c.powerKw * hours) / s.batteryKwh * 100) * 10) / 10);
}

export function classify(c: Charger, clock: number): { kind: AlertKind; reason: string } | null {
  const s = c.session;
  if (clock - c.heartbeatMin >= OFFLINE_MIN)
    return { kind: "offline", reason: `no heartbeat for ${clock - c.heartbeatMin} min; last reported ${c.status}` };
  if (c.status === "Faulted")
    return s ? { kind: "fault", reason: `charger reports ${c.errorCode} with ${s.vehicle} plugged in` } : null;
  if (!s || c.status === "Available") return null;
  if (s.soc >= s.targetSoc) return null;
  const idle = clock - c.lastPowerMin;
  if (c.powerKw < 1 && idle >= STALL_MIN && clock - c.plugInMin >= STALL_MIN)
    return { kind: "stalled", reason: `${s.vehicle} at ${s.soc}% has drawn no power for ${idle} min (status ${c.status})` };
  if (c.status === "Charging" && clock - c.plugInMin >= STALL_MIN) {
    const p = projectedSoc(c, clock);
    if (p < s.requiredSoc)
      return { kind: "will-miss-departure", reason: `${s.vehicle} reaches ${p}% by departure; route needs ${s.requiredSoc}%` };
  }
  return null;
}

export function detect(chargers: Charger[], clock: number): Alert[] {
  const out: Alert[] = [];
  for (const c of chargers) {
    const hit = classify(c, clock);
    if (!hit || c.ack === hit.kind) continue;
    out.push({ id: `${c.id}:${hit.kind}`, chargerId: c.id, site: c.site, ...hit });
  }
  return out;
}

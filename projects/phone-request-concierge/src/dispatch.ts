import { Attempt, Dispatch, Service } from "./types";

export interface Provider { id: string; label: string; services: Service[]; wheelchair: boolean }
export const PROVIDERS: Provider[] = [
  { id: "rides-a", label: "Rides A", services: ["ride"], wheelchair: false },
  { id: "rides-b", label: "Rides B (wheelchair vans)", services: ["ride"], wheelchair: true },
  { id: "rides-c", label: "Rides C (wheelchair vans)", services: ["ride"], wheelchair: true },
  { id: "meals-a", label: "Meals A", services: ["meal"], wheelchair: false },
  { id: "meals-b", label: "Meals B", services: ["meal"], wheelchair: false },
  { id: "pharmacy-a", label: "Pharmacy delivery", services: ["medication"], wheelchair: false },
  { id: "grocer-a", label: "Grocer A", services: ["grocery"], wheelchair: false },
  { id: "grocer-b", label: "Grocer B", services: ["grocery"], wheelchair: false },
  { id: "handy-a", label: "Home repair A", services: ["home"], wheelchair: false },
];

export function eligible(service: Service, needs: string[]): Provider[] {
  const wc = needs.includes("wheelchair");
  return PROVIDERS.filter((p) => p.services.includes(service) && (!wc || p.wheelchair));
}

export const MAX_ATTEMPTS = 3;
export const ATTEMPT_MIN = 2;
export const BREAKER_FAILS = 3;
export const BREAKER_OPEN_MIN = 20;

export type Call = (provider: string, atMin: number) => boolean;

export class Breaker {
  private fails = new Map<string, number>();
  private openUntil = new Map<string, number>();
  isOpen(id: string, now: number) { return (this.openUntil.get(id) ?? -1) > now; }
  record(id: string, ok: boolean, now: number) {
    if (ok) return void this.fails.set(id, 0);
    const n = (this.fails.get(id) ?? 0) + 1;
    this.fails.set(id, n);
    if (n >= BREAKER_FAILS) { this.openUntil.set(id, now + BREAKER_OPEN_MIN); this.fails.set(id, 0); }
  }
}

export function dispatch(service: Service, needs: string[], startMin: number, call: Call, breaker = new Breaker(), failover = true): Dispatch {
  const pool = eligible(service, needs);
  if (pool.length === 0) return { outcome: "escalated", attempts: [], reason: `no provider can serve ${needs.join(", ") || service}` };
  const attempts: Attempt[] = [];
  let now = startMin;
  const limit = failover ? MAX_ATTEMPTS : 1;
  let live = failover ? pool.filter((p) => !breaker.isOpen(p.id, now)) : pool.slice(0, 1);
  for (const p of failover ? pool.filter((x) => !live.includes(x)) : []) attempts.push({ provider: p.id, ok: false, atMin: now, skipped: "circuit-open" });
  if (live.length === 0) live = pool;
  for (let i = 0; i < limit; i++) {
    const p = live[i % live.length];
    const ok = call(p.id, now);
    breaker.record(p.id, ok, now);
    attempts.push({ provider: p.id, ok, atMin: now });
    if (ok) return { outcome: "assigned", provider: p.id, attempts };
    now += ATTEMPT_MIN;
  }
  return { outcome: "escalated", attempts, reason: `${limit} attempt${limit > 1 ? "s" : ""} failed` };
}

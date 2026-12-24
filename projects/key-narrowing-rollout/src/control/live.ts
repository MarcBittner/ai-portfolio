import type pg from "pg";
import { countOf, streamsOf, type GatewayCount, type Position } from "./collector.ts";

export const SEATS = 5;
const SEAT_IDLE_MS = 15_000;
const SEAT_MAX_MS = 20 * 60_000;
/** A call is reported within a second. One that is older and not here is missing. */
const GRACE_MS = 2500;

interface Seat { since: number; seen: number; positions: Record<string, { at: number; p: Position | null }[]> }
export interface CallerState { calls: number; failed: number; lastError: string | null; via: "key" | "token" | null }

/** Who watches live, and whether the reports of their gateways are complete. */
export class Live {
  private seats = new Map<string, Seat>();
  callers = new Map<string, Record<string, CallerState>>();
  callersMemoryMb: number | null = null;
  callersSeen = 0;
  private timer: NodeJS.Timeout;
  private busy = false;
  private last = Date.now();
  private pool: pg.Pool;
  private gateways: Record<string, string>;
  private headers: Record<string, string>;

  constructor(pool: pg.Pool, gateways: Record<string, string>, internalToken: string) {
    this.pool = pool; this.gateways = gateways;
    this.headers = { "x-internal": internalToken, "content-type": "application/json" };
    this.timer = setInterval(() => { if (!this.busy) { this.busy = true; this.tick().catch((e) => console.error(`live: ${e.message}`)).finally(() => { this.busy = false; }); } }, 1000);
  }
  stop() { clearInterval(this.timer); }

  take(org: string): boolean {
    if (this.seats.has(org)) return true;
    if (this.seats.size >= SEATS) return false;
    this.seats.set(org, { since: Date.now(), seen: Date.now(), positions: {} });
    // The question makes each gateway load the keys of this organisation before its callers start.
    for (const g of Object.keys(this.gateways)) void this.ask(g, `position?org=${org}`);
    return true;
  }
  leave(org: string) { this.seats.delete(org); this.callers.delete(org); }
  seen(org: string) { const s = this.seats.get(org); if (s) s.seen = Date.now(); }
  /** The gateway has just said so; do not wait a second for the next question. */
  paused(org: string, gateway: string, paused: boolean) { const p = this.seats.get(org)?.positions[gateway]?.at(-1)?.p; if (p) p.paused = paused; }
  has(org: string) { return this.seats.has(org); }
  get orgs() { return [...this.seats.keys()]; }
  about(org: string) {
    const now = Date.now(), ends = [...this.seats.values()].map((s) => s.since + SEAT_MAX_MS - now);
    return { mine: this.has(org), used: this.seats.size, of: SEATS, freeInSeconds: this.seats.size < SEATS ? 0 : Math.max(1, Math.round(Math.min(...ends) / 1000)) };
  }

  async ask<T>(gateway: string, path: string, body?: unknown): Promise<T | null> {
    try {
      const r = await fetch(`${this.gateways[gateway]}/internal/${path}`, { headers: this.headers, signal: AbortSignal.timeout(6000), ...(body ? { method: "POST", body: JSON.stringify(body) } : {}) });
      return r.ok ? ((await r.json()) as T) : null;
    } catch { return null; }
  }

  private async tick() {
    const now = Date.now(), passed = Math.min(now - this.last, 3000);
    this.last = now;
    await this.pool.query("update revocation_feed set published_at = now()");
    for (const [org, s] of this.seats) if (now - s.seen > SEAT_IDLE_MS || now - s.since > SEAT_MAX_MS) this.leave(org);
    await Promise.all([...this.seats].map(async ([org, s]) => {
      await Promise.all(Object.keys(this.gateways).map(async (g) => {
        const p = await this.ask<Position>(g, `position?org=${org}`), list = (s.positions[g] ??= []);
        list.push({ at: Date.now(), p });
        while (list.length > 2 && list[1]!.at < Date.now() - GRACE_MS) list.shift();
      }));
      const counts = await this.counts(org);
      if (counts.every((c) => c.complete)) {
        await this.pool.query("update rollout r set watched_ms = watched_ms + $2 from api_key k where r.org = $1 and k.org = r.org and k.name = r.key and k.state in ('watching','went back') and r.watch_from is not null and k.revoked_at is null", [org, passed]);
      }
    }));
  }

  /** For the page: calls of the last moments are still on their way and do not count as missing. */
  async counts(org: string): Promise<GatewayCount[]> {
    const streams = await streamsOf(this.pool, org), seat = this.seats.get(org);
    return Object.keys(this.gateways).map((g) => {
      const list = seat?.positions[g] ?? [], old = list.find((x) => x.at <= Date.now() - GRACE_MS + 200) ?? list[0], newest = list.at(-1);
      const p = newest && newest.p === null ? null : (old?.p ?? { boot: streams.find((s) => s.gateway === g)?.boot ?? "", handled: 0 });
      return countOf(g, streams.find((s) => s.gateway === g), p, newest?.p?.paused ?? false);
    });
  }
  /** For the switch: ask every gateway to send what it has, then compare its own number with ours. */
  async exactCounts(org: string): Promise<GatewayCount[]> {
    const names = Object.keys(this.gateways);
    const positions = await Promise.all(names.map((g) => this.ask<Position>(g, "flush", { org })));
    const streams = await streamsOf(this.pool, org);
    return names.map((g, i) => countOf(g, streams.find((s) => s.gateway === g), positions[i]!));
  }
}

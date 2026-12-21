import { createHash } from "node:crypto";

export interface Placement { id: string; publisher: string; format: string; floorCpmMicros: number; available: number }
export interface Deal {
  id: string; placementId: string; impressions: number; bidCpmMicros: number;
  totalMicros: number; status: "booked"; principal: string; createdSeq: number;
}
export interface Principal { id: string; kind: "human" | "agent"; scopes: string[] }
export interface GatewayEvent { seq: number; type: string; data: unknown }

export const KEYS: Record<string, Principal> = {
  "demo-human-key": { id: "buyer-desk", kind: "human", scopes: ["read", "transact"] },
  "demo-agent-key": { id: "buying-agent-7", kind: "agent", scopes: ["read", "transact"] },
  "demo-readonly-key": { id: "analyst-agent", kind: "agent", scopes: ["read"] },
};

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public headers: Record<string, string> = {}) { super(message); }
}

export function seedInventory(): Placement[] {
  return [
    { id: "pl_news_home_300x250", publisher: "Daily Ledger", format: "display 300x250", floorCpmMicros: 4_200_000, available: 2_000_000 },
    { id: "pl_news_video_preroll", publisher: "Daily Ledger", format: "video pre-roll 15s", floorCpmMicros: 14_500_000, available: 600_000 },
    { id: "pl_sport_live_banner", publisher: "Match Day Network", format: "display 728x90", floorCpmMicros: 3_100_000, available: 3_500_000 },
    { id: "pl_podcast_midroll", publisher: "Long Drive Audio", format: "audio mid-roll 30s", floorCpmMicros: 18_000_000, available: 250_000 },
    { id: "pl_ctv_homescreen", publisher: "Living Room TV", format: "connected-TV home tile", floorCpmMicros: 26_000_000, available: 400_000 },
    { id: "pl_recipe_native", publisher: "Pantry Pages", format: "native card", floorCpmMicros: 2_400_000, available: 1_200_000 },
  ];
}

export interface CreateDealInput { placementId: string; impressions: number; bidCpmMicros: number }
export interface Result<T> { value: T; replay: boolean }

interface Bucket { tokens: number; at: number }

export class Gateway {
  inventory = new Map<string, Placement>();
  deals = new Map<string, Deal>();
  events: GatewayEvent[] = [];
  private seq = 0;
  private dealSeq = 0;
  private idem = new Map<string, { fp: string; deal: Deal }>();
  private buckets = new Map<string, Bucket>();
  private listeners = new Set<(e: GatewayEvent) => void>();
  constructor(public ratePerSec = 50, public burst = 100, private now: () => number = Date.now) {
    for (const p of seedInventory()) this.inventory.set(p.id, p);
  }

  authenticate(header: string | undefined, scope: string): Principal {
    const m = /^Bearer (.+)$/.exec(header ?? "");
    if (!m) throw new ApiError(401, "missing_credentials", "Send Authorization: Bearer <key>", { "WWW-Authenticate": "Bearer" });
    const p = KEYS[m[1]];
    if (!p) throw new ApiError(401, "invalid_key", "Unknown key");
    if (!p.scopes.includes(scope)) throw new ApiError(403, "insufficient_scope", `Key ${p.id} lacks scope '${scope}'`);
    this.limit(p.id);
    return p;
  }

  private limit(id: string) {
    const t = this.now();
    const b = this.buckets.get(id) ?? { tokens: this.burst, at: t };
    b.tokens = Math.min(this.burst, b.tokens + ((t - b.at) / 1000) * this.ratePerSec);
    b.at = t;
    if (b.tokens < 1) {
      this.buckets.set(id, b);
      throw new ApiError(429, "rate_limited", "Too many requests", { "Retry-After": String(Math.ceil((1 - b.tokens) / this.ratePerSec) || 1) });
    }
    b.tokens -= 1;
    this.buckets.set(id, b);
  }

  subscribe(fn: (e: GatewayEvent) => void) { this.listeners.add(fn); return () => this.listeners.delete(fn); }

  private emit(type: string, data: unknown) {
    const e = { seq: ++this.seq, type, data };
    this.events.push(e);
    if (this.events.length > 500) this.events.shift();
    for (const l of this.listeners) l(e);
    return e;
  }

  eventsAfter(seq: number) { return this.events.filter((e) => e.seq > seq); }

  search(maxFloorMicros?: number, minAvailable = 0) {
    return [...this.inventory.values()].filter((p) => p.available >= minAvailable && (maxFloorMicros === undefined || p.floorCpmMicros <= maxFloorMicros));
  }

  createDeal(p: Principal, idemKey: string | undefined, input: CreateDealInput): Result<Deal> {
    if (!idemKey) throw new ApiError(400, "idempotency_key_required", "Send an Idempotency-Key header");
    if (!input || typeof input.placementId !== "string" || !Number.isInteger(input.impressions) || input.impressions <= 0 || !Number.isInteger(input.bidCpmMicros) || input.bidCpmMicros <= 0)
      throw new ApiError(422, "invalid_deal", "placementId, positive integer impressions and bidCpmMicros are required");
    const scoped = `${p.id}:${idemKey}`;
    const fp = createHash("sha256").update(JSON.stringify([input.placementId, input.impressions, input.bidCpmMicros])).digest("hex");
    const prior = this.idem.get(scoped);
    if (prior) {
      if (prior.fp !== fp) throw new ApiError(422, "idempotency_key_reused", "This Idempotency-Key was used with a different request");
      return { value: prior.deal, replay: true };
    }
    const pl = this.inventory.get(input.placementId);
    if (!pl) throw new ApiError(404, "unknown_placement", `No placement ${input.placementId}`);
    if (input.bidCpmMicros < pl.floorCpmMicros) {
      this.emit("deal.rejected", { placementId: pl.id, reason: "below_floor", floorCpmMicros: pl.floorCpmMicros, by: p.id });
      throw new ApiError(409, "below_floor", `Bid is below the floor of ${pl.floorCpmMicros} micros CPM`);
    }
    if (input.impressions > pl.available) {
      this.emit("deal.rejected", { placementId: pl.id, reason: "insufficient_inventory", available: pl.available, by: p.id });
      throw new ApiError(409, "insufficient_inventory", `Only ${pl.available} impressions left on ${pl.id}`);
    }
    pl.available -= input.impressions;
    const deal: Deal = {
      id: `deal_${String(++this.dealSeq).padStart(6, "0")}`, placementId: pl.id, impressions: input.impressions,
      bidCpmMicros: input.bidCpmMicros, totalMicros: Math.round((input.impressions / 1000) * input.bidCpmMicros),
      status: "booked", principal: p.id, createdSeq: this.seq + 1,
    };
    this.deals.set(deal.id, deal);
    this.idem.set(scoped, { fp, deal });
    this.emit("deal.created", { id: deal.id, placementId: pl.id, impressions: deal.impressions, totalMicros: deal.totalMicros, by: p.id, kind: p.kind });
    if (pl.available < 100_000) this.emit("inventory.low", { placementId: pl.id, available: pl.available });
    return { value: deal, replay: false };
  }

  negotiate(p: Principal, placementId: string, impressions: number, bidCpmMicros: number) {
    const pl = this.inventory.get(placementId);
    if (!pl) throw new ApiError(404, "unknown_placement", `No placement ${placementId}`);
    if (impressions > pl.available) return { outcome: "rejected", reason: "insufficient_inventory", available: pl.available };
    if (bidCpmMicros >= pl.floorCpmMicros) return { outcome: "accept", placementId, impressions, bidCpmMicros };
    if (bidCpmMicros >= pl.floorCpmMicros * 0.9) return { outcome: "counter", placementId, impressions, bidCpmMicros: pl.floorCpmMicros, note: "Within 10% of floor: counter at floor." };
    return { outcome: "reject", reason: "bid_far_below_floor", floorCpmMicros: pl.floorCpmMicros };
  }

  burstRun(p: Principal, n: number, placementId: string, impressionsEach: number) {
    const started = process.hrtime.bigint();
    let booked = 0, rejected = 0;
    const before = this.inventory.get(placementId)?.available ?? 0;
    const pl = this.inventory.get(placementId);
    if (!pl) throw new ApiError(404, "unknown_placement", `No placement ${placementId}`);
    const tag = Math.random().toString(36).slice(2, 8);
    for (let i = 0; i < n; i++) {
      try { this.createDeal(p, `burst-${tag}-${i}`, { placementId, impressions: impressionsEach, bidCpmMicros: pl.floorCpmMicros }); booked++; }
      catch { rejected++; }
    }
    const ms = Number(process.hrtime.bigint() - started) / 1e6;
    const after = pl.available;
    return { requested: n, booked, rejected, impressionsBooked: before - after, inventoryBefore: before, inventoryAfter: after, oversold: after < 0, ms: Math.round(ms * 10) / 10, dealsPerSec: Math.round(n / Math.max(ms / 1000, 0.0001)) };
  }
}

export const money = (micros: number) => ({ amountMicros: micros, currency: "USD" });

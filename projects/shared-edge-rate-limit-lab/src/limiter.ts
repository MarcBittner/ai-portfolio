import { SharedStore, StoreDown } from "./store.ts";

export type FailMode = "open" | "closed" | "local";
export interface Plan {
  ratePerSec: number;
  burst: number;
}
export interface Decision {
  allowed: boolean;
  reason: "ok" | "limited" | "store-down-open" | "store-down-closed" | "store-down-local";
  remaining: number;
}

export class LocalBuckets {
  private b = new Map<string, { tokens: number; at: number }>();
  take(key: string, now: number, rate: number, burst: number) {
    const cur = this.b.get(key) ?? { tokens: burst, at: now };
    const tokens = Math.min(burst, cur.tokens + ((now - cur.at) / 1000) * rate);
    const ok = tokens >= 1;
    this.b.set(key, { tokens: ok ? tokens - 1 : tokens, at: now });
    return { ok, remaining: Math.floor(ok ? tokens - 1 : tokens) };
  }
}

export class GlobalLimiter {
  private local = new LocalBuckets();
  private store: SharedStore;
  private nodes: number;
  private failMode: FailMode;
  constructor(store: SharedStore, nodes: number, failMode: FailMode) {
    this.store = store;
    this.nodes = nodes;
    this.failMode = failMode;
  }

  check(tenant: string, plan: Plan, now: number): Decision {
    try {
      const r = this.store.takeToken(tenant, now, plan.ratePerSec, plan.burst);
      return { allowed: r.ok, reason: r.ok ? "ok" : "limited", remaining: r.remaining };
    } catch (e) {
      if (!(e instanceof StoreDown)) throw e;
      if (this.failMode === "open") return { allowed: true, reason: "store-down-open", remaining: -1 };
      if (this.failMode === "closed") return { allowed: false, reason: "store-down-closed", remaining: 0 };
      const r = this.local.take(tenant, now, plan.ratePerSec / this.nodes, Math.max(1, plan.burst / this.nodes));
      return { allowed: r.ok, reason: "store-down-local", remaining: r.remaining };
    }
  }
}

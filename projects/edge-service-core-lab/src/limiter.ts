export type Clock = () => number;

export interface Store {
  /** Atomically adds one hit to the sliding window and returns the weighted count including it. */
  hit(key: string, windowMs: number, now: number, limit: number): { count: number; allowed: boolean };
}

/** One shared counter store, the stand-in for Redis: every node talks to the same instance. */
export class SharedStore implements Store {
  private buckets = new Map<string, { start: number; cur: number; prev: number }>();

  hit(key: string, windowMs: number, now: number, limit: number) {
    const start = Math.floor(now / windowMs) * windowMs;
    let b = this.buckets.get(key);
    if (!b) b = { start, cur: 0, prev: 0 };
    if (b.start !== start) {
      b = { start, cur: 0, prev: start - b.start === windowMs ? b.cur : 0 };
    }
    const weight = 1 - (now - start) / windowMs;
    const count = b.cur + 1 + b.prev * weight;
    const allowed = count <= limit;
    if (allowed) b.cur += 1;
    this.buckets.set(key, b);
    return { count: Math.round(count * 100) / 100, allowed };
  }
}

export interface Decision {
  allowed: boolean;
  limit: number;
  remaining: number;
  retryAfterSec: number;
  node: string;
}

export class RateLimiter {
  private store: Store;
  private clock: Clock;
  private node: string;
  private windowMs: number;

  constructor(store: Store, clock: Clock, node: string, windowMs = 1000) {
    this.store = store;
    this.clock = clock;
    this.node = node;
    this.windowMs = windowMs;
  }

  check(key: string, limit: number): Decision {
    const now = this.clock();
    const r = this.store.hit(key, this.windowMs, now, limit);
    const remaining = Math.max(0, Math.floor(limit - r.count));
    const windowEnd = (Math.floor(now / this.windowMs) + 1) * this.windowMs;
    return {
      allowed: r.allowed,
      limit,
      remaining: r.allowed ? remaining : 0,
      retryAfterSec: r.allowed ? 0 : Math.max(1, Math.ceil((windowEnd - now) / 1000)),
      node: this.node,
    };
  }
}

export interface FleetResult {
  mode: "per-node" | "shared";
  offered: number;
  allowed: number;
  limit: number;
  overshootPct: number;
  perNode: number[];
}

/** Same offered load, spread round-robin over N nodes, against a per-node or a shared counter. */
export function simulateFleet(opts: { nodes: number; offered: number; limit: number; mode: "per-node" | "shared" }): FleetResult {
  const { nodes, offered, limit, mode } = opts;
  let t = 0;
  const clock = () => t;
  const shared = new SharedStore();
  const limiters = Array.from({ length: nodes }, (_, i) =>
    new RateLimiter(mode === "shared" ? shared : new SharedStore(), clock, `n${i + 1}`),
  );
  const perNode = new Array(nodes).fill(0);
  let allowed = 0;
  for (let i = 0; i < offered; i++) {
    t = Math.floor((i / offered) * 900);
    const n = i % nodes;
    if (limiters[n]!.check("tenant-acme", limit).allowed) {
      allowed++;
      perNode[n]++;
    }
  }
  return { mode, offered, allowed, limit, overshootPct: Math.round(((allowed - limit) / limit) * 1000) / 10, perNode };
}

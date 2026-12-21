export type Clock = () => number;

export class KeyValueStore {
  private readonly data = new Map<string, { v: unknown; exp: number }>();
  private readonly now: Clock;

  constructor(now: Clock = Date.now) {
    this.now = now;
  }

  get<T>(k: string): T | undefined {
    const e = this.data.get(k);
    if (!e) return undefined;
    if (e.exp <= this.now()) {
      this.data.delete(k);
      return undefined;
    }
    return e.v as T;
  }

  set(k: string, v: unknown, ttlMs: number): void {
    this.data.set(k, { v, exp: this.now() + ttlMs });
  }

  setNx(k: string, v: unknown, ttlMs: number): boolean {
    if (this.get(k) !== undefined) return false;
    this.set(k, v, ttlMs);
    return true;
  }
}

export interface Limit {
  burst: number;
  perSecond: number;
}

export interface LimitDecision {
  allowed: boolean;
  remaining: number;
  retryAfterMs: number;
  limit: number;
}

export class RateLimiter {
  private readonly kv: KeyValueStore;
  private readonly now: Clock;

  constructor(kv: KeyValueStore, now: Clock = Date.now) {
    this.kv = kv;
    this.now = now;
  }

  take(key: string, lim: Limit): LimitDecision {
    const t = this.now();
    const b = this.kv.get<{ tokens: number; at: number }>(`rl:${key}`) ?? { tokens: lim.burst, at: t };
    const tokens = Math.min(lim.burst, b.tokens + ((t - b.at) / 1000) * lim.perSecond);
    if (tokens < 1) {
      this.kv.set(`rl:${key}`, { tokens, at: t }, 60_000);
      return { allowed: false, remaining: 0, retryAfterMs: Math.ceil(((1 - tokens) / lim.perSecond) * 1000), limit: lim.burst };
    }
    this.kv.set(`rl:${key}`, { tokens: tokens - 1, at: t }, 60_000);
    return { allowed: true, remaining: Math.floor(tokens - 1), retryAfterMs: 0, limit: lim.burst };
  }
}

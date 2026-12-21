export interface Bucket {
  tokens: number;
  at: number;
}

export class StoreDown extends Error {}

export class SharedStore {
  down = false;
  ops = 0;
  private buckets = new Map<string, Bucket>();

  takeToken(key: string, now: number, ratePerSec: number, burst: number): { ok: boolean; remaining: number } {
    if (this.down) throw new StoreDown("shared store unreachable");
    this.ops++;
    const b = this.buckets.get(key) ?? { tokens: burst, at: now };
    const tokens = Math.min(burst, b.tokens + ((now - b.at) / 1000) * ratePerSec);
    const ok = tokens >= 1;
    this.buckets.set(key, { tokens: ok ? tokens - 1 : tokens, at: now });
    return { ok, remaining: Math.floor(ok ? tokens - 1 : tokens) };
  }
}

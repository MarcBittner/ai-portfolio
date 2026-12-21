export interface CacheStats {
  hits: number;
  misses: number;
  stale: number;
  coalesced: number;
  loads: number;
}

interface Entry<T> {
  value: T;
  freshUntil: number;
  staleUntil: number;
}

/** TTL cache with single-flight loads (one upstream call per key at a time) and stale-while-revalidate. */
export class ReadThroughCache<T> {
  private map = new Map<string, Entry<T>>();
  private inflight = new Map<string, Promise<T>>();
  stats: CacheStats = { hits: 0, misses: 0, stale: 0, coalesced: 0, loads: 0 };

  private clock: () => number;
  private ttlMs: number;
  private staleMs: number;
  private maxEntries: number;

  constructor(clock: () => number, ttlMs: number, staleMs: number, maxEntries = 500) {
    this.clock = clock;
    this.ttlMs = ttlMs;
    this.staleMs = staleMs;
    this.maxEntries = maxEntries;
  }

  async get(key: string, load: () => Promise<T>): Promise<{ value: T; source: "hit" | "miss" | "stale" | "coalesced" }> {
    const now = this.clock();
    const e = this.map.get(key);
    if (e && now < e.freshUntil) {
      this.stats.hits++;
      this.touch(key, e);
      return { value: e.value, source: "hit" };
    }
    if (e && now < e.staleUntil) {
      this.stats.stale++;
      void this.refresh(key, load).catch(() => {});
      return { value: e.value, source: "stale" };
    }
    const pending = this.inflight.get(key);
    if (pending) {
      this.stats.coalesced++;
      return { value: await pending, source: "coalesced" };
    }
    this.stats.misses++;
    return { value: await this.refresh(key, load), source: "miss" };
  }

  private refresh(key: string, load: () => Promise<T>): Promise<T> {
    const existing = this.inflight.get(key);
    if (existing) return existing;
    this.stats.loads++;
    const p = load()
      .then((value) => {
        const now = this.clock();
        this.touch(key, { value, freshUntil: now + this.ttlMs, staleUntil: now + this.ttlMs + this.staleMs });
        return value;
      })
      .finally(() => this.inflight.delete(key));
    this.inflight.set(key, p);
    return p;
  }

  private touch(key: string, e: Entry<T>) {
    this.map.delete(key);
    this.map.set(key, e);
    if (this.map.size > this.maxEntries) this.map.delete(this.map.keys().next().value as string);
  }

  get size() {
    return this.map.size;
  }
}

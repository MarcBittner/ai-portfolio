export class SingleFlightCache<V> {
  originCalls = 0;
  private entries = new Map<string, { value: V; expires: number }>();
  private inflight = new Map<string, Promise<V>>();
  private ttlMs: number;
  private origin: (key: string) => Promise<V>;
  private singleFlight: boolean;
  constructor(ttlMs: number, origin: (key: string) => Promise<V>, singleFlight = true) {
    this.ttlMs = ttlMs;
    this.origin = origin;
    this.singleFlight = singleFlight;
  }

  async get(key: string, now: number): Promise<V> {
    const hit = this.entries.get(key);
    if (hit && hit.expires > now) return hit.value;
    const pending = this.singleFlight ? this.inflight.get(key) : undefined;
    if (pending) return pending;
    this.originCalls++;
    const p = this.origin(key).then((value) => {
      this.entries.set(key, { value, expires: now + this.ttlMs });
      return value;
    });
    if (this.singleFlight) {
      this.inflight.set(key, p);
      p.finally(() => this.inflight.delete(key)).catch(() => {});
    }
    return p;
  }
}

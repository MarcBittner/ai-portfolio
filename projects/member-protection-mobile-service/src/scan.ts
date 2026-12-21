import type { Clock } from "./pipeline.ts";

export interface Broker {
  name: string;
  check(memberId: string): Promise<{ listed: boolean; detail: string }>;
}

export interface SourceResult {
  source: string;
  status: "clear" | "listed" | "failed" | "skipped";
  detail: string;
}

export interface ScanReport {
  memberId: string;
  scannedAt: number;
  results: SourceResult[];
  cached: boolean;
}

export const CONCURRENCY = 3;
export const CACHE_TTL_MS = 60_000;
export const BREAKER_THRESHOLD = 2;
export const BREAKER_COOLDOWN_MS = 30_000;

export class Breaker {
  private failures = 0;
  private openedAt = 0;
  private clock: Clock;
  constructor(clock: Clock) {
    this.clock = clock;
  }
  allow(): boolean {
    return this.failures < BREAKER_THRESHOLD || this.clock() - this.openedAt >= BREAKER_COOLDOWN_MS;
  }
  get open(): boolean {
    return !this.allow();
  }
  ok(): void {
    this.failures = 0;
  }
  fail(): void {
    this.failures += 1;
    if (this.failures >= BREAKER_THRESHOLD) this.openedAt = this.clock();
  }
}

export class Scanner {
  readonly breakers = new Map<string, Breaker>();
  private cache = new Map<string, ScanReport>();
  private inflight = new Map<string, Promise<ScanReport>>();
  runs = 0;
  peak = 0;
  private active = 0;

  private brokers: Broker[];
  private clock: Clock;
  constructor(brokers: Broker[], clock: Clock) {
    this.brokers = brokers;
    this.clock = clock;
    for (const b of brokers) this.breakers.set(b.name, new Breaker(clock));
  }

  async scan(memberId: string, fresh = false): Promise<ScanReport> {
    const hit = this.cache.get(memberId);
    if (hit && !fresh && this.clock() - hit.scannedAt < CACHE_TTL_MS) return { ...hit, cached: true };
    const running = this.inflight.get(memberId);
    if (running) return { ...(await running), cached: true };
    const p = this.run(memberId).finally(() => this.inflight.delete(memberId));
    this.inflight.set(memberId, p);
    return p;
  }

  private async run(memberId: string): Promise<ScanReport> {
    this.runs += 1;
    const results: SourceResult[] = new Array(this.brokers.length);
    let next = 0;
    const worker = async (): Promise<void> => {
      while (next < this.brokers.length) {
        const i = next++;
        results[i] = await this.one(this.brokers[i]!, memberId);
      }
    };
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, this.brokers.length) }, worker));
    const report: ScanReport = { memberId, scannedAt: this.clock(), results, cached: false };
    this.cache.set(memberId, report);
    return report;
  }

  private async one(b: Broker, memberId: string): Promise<SourceResult> {
    const br = this.breakers.get(b.name)!;
    if (!br.allow()) return { source: b.name, status: "skipped", detail: "circuit open, retrying later" };
    this.active += 1;
    this.peak = Math.max(this.peak, this.active);
    try {
      const r = await b.check(memberId);
      br.ok();
      return { source: b.name, status: r.listed ? "listed" : "clear", detail: r.detail };
    } catch (e) {
      br.fail();
      return { source: b.name, status: "failed", detail: (e as Error).message };
    } finally {
      this.active -= 1;
    }
  }

  state(): { runs: number; peakConcurrency: number; breakers: Record<string, boolean> } {
    return { runs: this.runs, peakConcurrency: this.peak, breakers: Object.fromEntries([...this.breakers].map(([k, v]) => [k, v.open])) };
  }
}

const LISTED: Record<string, string[]> = {
  "alice-ceo": ["people-search-a", "address-aggregator"],
  "bob-cfo": ["people-search-b"],
};

export class SimulatedBroker implements Broker {
  failing = false;
  readonly name: string;
  private delayMs: number;
  constructor(name: string, delayMs = 40) {
    this.name = name;
    this.delayMs = delayMs;
  }
  async check(memberId: string): Promise<{ listed: boolean; detail: string }> {
    await new Promise((r) => setTimeout(r, this.delayMs));
    if (this.failing) throw new Error("upstream timeout");
    const listed = (LISTED[memberId] ?? []).includes(this.name);
    return { listed, detail: listed ? "profile found with home address" : "no listing" };
  }
}

export function makeBrokers(): SimulatedBroker[] {
  return ["people-search-a", "people-search-b", "address-aggregator", "marketing-list", "court-records"].map((n) => new SimulatedBroker(n));
}

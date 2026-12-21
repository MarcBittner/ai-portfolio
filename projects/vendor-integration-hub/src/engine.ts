import { Breaker, Bulkhead } from "./breaker.ts";
import { EventBus, type BusOptions, type Rec } from "./bus.ts";
import { isVerification } from "./contracts.ts";
import { KeyValueStore, RateLimiter, type Clock } from "./kv.ts";
import { VendorFleet } from "./vendors.ts";
import { KINDS, PermanentError, type Kind, type Subject, type Verification } from "./types.ts";

export interface Job {
  checkId: string;
  kind: Kind;
  subject: Subject;
}

export interface Check {
  id: string;
  subject: Subject;
  kinds: Kind[];
  createdAt: number;
  results: Partial<Record<Kind, Verification>>;
  failed: Partial<Record<Kind, string>>;
}

export type CheckStatus = "processing" | "completed" | "needs_attention";

export function statusOf(c: Check): CheckStatus {
  const resolved = c.kinds.filter((k) => c.results[k] || c.failed[k]).length;
  if (resolved < c.kinds.length) return "processing";
  return Object.keys(c.failed).length ? "needs_attention" : "completed";
}

export class Engine {
  readonly kv: KeyValueStore;
  readonly limiter: RateLimiter;
  readonly fleet: VendorFleet;
  readonly bus: EventBus<Job>;
  readonly checks = new Map<string, Check>();
  readonly breakers = new Map<string, Breaker>();
  readonly bulkheads = new Map<string, Bulkhead>();
  private seq = 0;

  constructor(opts: { bus?: BusOptions; fleet?: VendorFleet; now?: Clock; breakerCoolMs?: number } = {}) {
    const now = opts.now ?? Date.now;
    this.kv = new KeyValueStore(now);
    this.limiter = new RateLimiter(this.kv, now);
    this.fleet = opts.fleet ?? new VendorFleet();
    for (const k of KINDS) {
      const v = this.fleet.vendorFor(k);
      this.breakers.set(v, new Breaker(5, opts.breakerCoolMs ?? 3000, now));
      this.bulkheads.set(v, new Bulkhead(3));
    }
    this.bus = new EventBus<Job>((rec) => this.handle(rec), { now, ...opts.bus });
    this.bus.start();
  }

  stop(): void {
    this.bus.stop();
  }

  create(subject: Subject, kinds: Kind[]): Check {
    const id = `chk_${(++this.seq).toString(36).padStart(4, "0")}${Math.floor(Math.random() * 1296).toString(36)}`;
    const check: Check = { id, subject, kinds, createdAt: Date.now(), results: {}, failed: {} };
    if (this.bus.lag + kinds.length > this.bus.highWatermark) this.bus.reject(id);
    this.checks.set(id, check);
    for (const kind of kinds) this.bus.publish(`${id}:${kind}`, { checkId: id, kind, subject });
    return check;
  }

  private async handle(rec: Rec<Job>): Promise<void> {
    const { checkId, kind, subject } = rec.value;
    const check = this.checks.get(checkId);
    if (!check) return;
    const vendor = this.fleet.vendorFor(kind);
    try {
      const out = await this.bulkheads.get(vendor)!.run(() => this.breakers.get(vendor)!.run(vendor, () => this.fleet.call(kind, subject)));
      if (!isVerification(out)) throw new PermanentError(`${vendor}: adapter output violates the internal contract`, 500);
      check.results[kind] = out;
      delete check.failed[kind];
    } catch (e) {
      const err = e as Error & { retryable?: boolean };
      if (err.retryable === false || rec.attempt + 1 >= this.bus.maxAttempts) check.failed[kind] = err.message;
      throw e;
    }
  }

  replay(id: string): boolean {
    const dl = this.bus.dlq.find((d) => d.id === id);
    if (!dl) return false;
    delete this.checks.get(dl.rec.value.checkId)?.failed[dl.rec.value.kind];
    return this.bus.replay(id);
  }
}

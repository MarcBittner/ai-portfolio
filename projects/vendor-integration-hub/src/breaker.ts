import type { Clock } from "./kv.ts";
import { RetryableError } from "./types.ts";

export type BreakerState = "closed" | "open" | "half-open";

export class Breaker {
  private fails = 0;
  private openedAt = 0;
  private trial = false;

  constructor(private readonly threshold = 5, private readonly coolMs = 3000, private readonly now: Clock = Date.now) {}

  get state(): BreakerState {
    if (this.fails < this.threshold) return "closed";
    return this.now() - this.openedAt >= this.coolMs ? "half-open" : "open";
  }

  async run<T>(vendor: string, fn: () => Promise<T>): Promise<T> {
    const s = this.state;
    if (s === "open" || (s === "half-open" && this.trial)) throw new RetryableError(`${vendor}: circuit open, call skipped`, 503);
    if (s === "half-open") this.trial = true;
    try {
      const out = await fn();
      this.fails = 0;
      return out;
    } catch (e) {
      if ((e as { retryable?: boolean }).retryable) {
        this.fails++;
        if (this.fails >= this.threshold) this.openedAt = this.now();
      }
      throw e;
    } finally {
      this.trial = false;
    }
  }
}

export class Bulkhead {
  private active = 0;
  private readonly waiters: (() => void)[] = [];
  constructor(private readonly max: number) {}

  get inFlight(): number {
    return this.active;
  }

  async run<T>(fn: () => Promise<T>): Promise<T> {
    if (this.active >= this.max) await new Promise<void>((r) => this.waiters.push(r));
    this.active++;
    try {
      return await fn();
    } finally {
      this.active--;
      this.waiters.shift()?.();
    }
  }
}

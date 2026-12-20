export type BreakerState = "closed" | "open" | "half-open";

export class Breaker {
  state: BreakerState = "closed";
  trips = 0;
  shortCircuited = 0;
  private failures = 0;
  private openedAt = 0;
  private readonly threshold: number;
  private readonly cooldownMs: number;
  private readonly now: () => number;
  constructor(threshold: number, cooldownMs: number, now: () => number = () => performance.now()) {
    this.threshold = threshold;
    this.cooldownMs = cooldownMs;
    this.now = now;
  }

  allow(): boolean {
    if (this.state === "open") {
      if (this.now() - this.openedAt < this.cooldownMs) {
        this.shortCircuited++;
        return false;
      }
      this.state = "half-open";
      return true;
    }
    if (this.state === "half-open") {
      this.shortCircuited++;
      return false;
    }
    return true;
  }

  onSuccess(): void {
    this.failures = 0;
    this.state = "closed";
  }

  onFailure(): void {
    this.failures++;
    if (this.state === "half-open" || this.failures >= this.threshold) {
      if (this.state !== "open") this.trips++;
      this.state = "open";
      this.openedAt = this.now();
    }
  }
}

export class Bulkhead {
  inFlight = 0;
  peak = 0;
  private waiting: (() => void)[] = [];
  readonly limit: number;
  constructor(limit: number) {
    this.limit = limit;
  }

  async run<T>(fn: () => Promise<T>): Promise<T> {
    if (this.inFlight >= this.limit) await new Promise<void>((resolve) => this.waiting.push(resolve));
    this.inFlight++;
    if (this.inFlight > this.peak) this.peak = this.inFlight;
    try {
      return await fn();
    } finally {
      this.inFlight--;
      this.waiting.shift()?.();
    }
  }
}

export class TimeoutError extends Error {}

export function withTimeout<T>(p: Promise<T>, ms: number): Promise<T> {
  let timer: ReturnType<typeof setTimeout>;
  const t = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new TimeoutError(`timeout after ${ms}ms`)), ms);
  });
  return Promise.race([p, t]).finally(() => clearTimeout(timer));
}

export const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export function percentile(sorted: number[], q: number): number {
  if (sorted.length === 0) return 0;
  const idx = Math.min(sorted.length - 1, Math.ceil(q * sorted.length) - 1);
  return sorted[Math.max(0, idx)]!;
}

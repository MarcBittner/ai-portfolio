export interface StepOpts { retries: number; backoffMs: number }
export interface StepEvent { key: string; attempt: number; status: "ok" | "retry" | "failed" | "cached"; startMs: number; endMs: number; error?: string }
export type FaultPlan = Record<string, number>;

export class Limiter {
  private active = 0;
  private waiting: (() => void)[] = [];
  constructor(private max: number) {}
  async run<T>(fn: () => Promise<T>): Promise<T> {
    if (this.active >= this.max) await new Promise<void>((r) => this.waiting.push(r));
    this.active++;
    try { return await fn(); } finally { this.active--; this.waiting.shift()?.(); }
  }
}

/** A run is identified by a key; a step finished under that key is never executed again, so replaying a run (or resuming after a crash) repeats no work and no model calls. */
export class Run {
  readonly events: StepEvent[] = [];
  private memo = new Map<string, unknown>();
  private t0 = Date.now();
  constructor(readonly runKey: string, private faults: FaultPlan = {}, private sleep: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms))) {}

  /** Same run key, fresh timeline: finished steps come back as "cached". */
  resume(faults: FaultPlan = {}): Run {
    const r = new Run(this.runKey, faults, this.sleep);
    r.memo = this.memo;
    return r;
  }

  private now() { return Date.now() - this.t0; }

  async step<T>(key: string, fn: () => Promise<T> | T, opts: StepOpts, limiter?: Limiter): Promise<{ ok: true; value: T } | { ok: false; error: string }> {
    if (this.memo.has(key)) {
      const t = this.now();
      this.events.push({ key, attempt: 0, status: "cached", startMs: t, endMs: t });
      return { ok: true, value: this.memo.get(key) as T };
    }
    const exec = async () => {
      let lastError = "";
      for (let attempt = 1; attempt <= opts.retries + 1; attempt++) {
        const startMs = this.now();
        try {
          if ((this.faults[key] ?? 0) >= attempt) throw new Error("injected fault: worker lost");
          const value = await fn();
          this.memo.set(key, value);
          this.events.push({ key, attempt, status: "ok", startMs, endMs: this.now() });
          return { ok: true as const, value };
        } catch (e) {
          lastError = e instanceof Error ? e.message : String(e);
          const last = attempt === opts.retries + 1;
          this.events.push({ key, attempt, status: last ? "failed" : "retry", startMs, endMs: this.now(), error: lastError });
          if (!last) await this.sleep(opts.backoffMs * 2 ** (attempt - 1));
        }
      }
      return { ok: false as const, error: lastError };
    };
    return limiter ? limiter.run(exec) : exec();
  }
}

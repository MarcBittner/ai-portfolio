import { BackpressureError } from "./types.ts";
import { hash } from "./rng.ts";

export interface Rec<T> {
  offset: number;
  partition: number;
  key: string;
  value: T;
  attempt: number;
}

export interface DeadLetter<T> {
  id: string;
  rec: Rec<T>;
  error: string;
  permanent: boolean;
  at: number;
}

export interface BusOptions {
  partitions?: number;
  highWatermark?: number;
  maxAttempts?: number;
  backoffBaseMs?: number;
  backoffCapMs?: number;
  rand?: () => number;
  now?: () => number;
  sleep?: (ms: number) => Promise<void>;
}

export type BusEvent = { t: number; type: "published" | "attempt" | "retry" | "done" | "dead" | "replayed" | "rejected"; detail: string };

export class EventBus<T> {
  private readonly logs: Rec<T>[][];
  private readonly committed: number[];
  private readonly wake: (() => void)[] = [];
  private pendingRetries = 0;
  private running = false;
  private seq = 0;
  readonly dlq: DeadLetter<T>[] = [];
  readonly events: BusEvent[] = [];
  readonly partitions: number;
  private readonly o: Required<BusOptions>;

  private readonly handler: (rec: Rec<T>) => Promise<void>;

  constructor(handler: (rec: Rec<T>) => Promise<void>, opts: BusOptions = {}) {
    this.handler = handler;
    this.o = {
      partitions: 3,
      highWatermark: 40,
      maxAttempts: 4,
      backoffBaseMs: 200,
      backoffCapMs: 2000,
      rand: Math.random,
      now: Date.now,
      sleep: (ms) => new Promise((r) => setTimeout(r, ms)),
      ...opts,
    };
    this.partitions = this.o.partitions;
    this.logs = Array.from({ length: this.partitions }, () => []);
    this.committed = Array.from({ length: this.partitions }, () => 0);
  }

  get lag(): number {
    return this.logs.reduce((n, l, i) => n + l.length - this.committed[i]!, 0) + this.pendingRetries;
  }

  get highWatermark(): number {
    return this.o.highWatermark;
  }

  get maxAttempts(): number {
    return this.o.maxAttempts;
  }

  reject(key: string): never {
    this.emit("rejected", `${key}: lag ${this.lag} at high watermark ${this.o.highWatermark}`);
    throw new BackpressureError(this.lag, 1000);
  }

  private emit(type: BusEvent["type"], detail: string): void {
    this.events.push({ t: this.o.now(), type, detail });
    if (this.events.length > 300) this.events.shift();
  }

  publish(key: string, value: T): Rec<T> {
    if (this.lag >= this.o.highWatermark) this.reject(key);
    return this.append(key, value, 0);
  }

  private append(key: string, value: T, attempt: number): Rec<T> {
    const partition = hash(key) % this.partitions;
    const log = this.logs[partition]!;
    const rec: Rec<T> = { offset: log.length, partition, key, value, attempt };
    log.push(rec);
    this.wake[partition]?.();
    return rec;
  }

  replay(id: string): boolean {
    const i = this.dlq.findIndex((d) => d.id === id);
    if (i < 0) return false;
    const [d] = this.dlq.splice(i, 1);
    this.append(d!.rec.key, d!.rec.value, 0);
    this.emit("replayed", `${d!.rec.key} from dead-letter ${id}`);
    return true;
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    for (let p = 0; p < this.partitions; p++) void this.consume(p);
  }

  stop(): void {
    this.running = false;
    this.wake.forEach((w) => w?.());
  }

  async drain(timeoutMs = 10_000): Promise<void> {
    const end = this.o.now() + timeoutMs;
    while (this.lag > 0 && this.o.now() < end) await this.o.sleep(5);
  }

  private async consume(p: number): Promise<void> {
    const log = this.logs[p]!;
    while (this.running) {
      if (this.committed[p]! >= log.length) {
        await new Promise<void>((r) => (this.wake[p] = r));
        continue;
      }
      const rec = log[this.committed[p]!]!;
      await this.process(rec);
      this.committed[p]!++;
    }
  }

  private async process(rec: Rec<T>): Promise<void> {
    this.emit("attempt", `${rec.key} attempt ${rec.attempt + 1}`);
    try {
      await this.handler(rec);
      this.emit("done", `${rec.key}`);
    } catch (e) {
      const err = e as Error & { retryable?: boolean };
      const permanent = err.retryable === false;
      if (permanent || rec.attempt + 1 >= this.o.maxAttempts) {
        this.dlq.push({ id: `dl_${++this.seq}`, rec, error: err.message, permanent, at: this.o.now() });
        this.emit("dead", `${rec.key} -> dead-letter (${permanent ? "permanent error" : `${rec.attempt + 1} attempts`}): ${err.message}`);
        return;
      }
      const delay = Math.min(this.o.backoffCapMs, this.o.backoffBaseMs * 2 ** rec.attempt) * (0.5 + this.o.rand() / 2);
      this.emit("retry", `${rec.key} in ${Math.round(delay)}ms: ${err.message}`);
      this.pendingRetries++;
      void this.o.sleep(delay).then(() => {
        this.pendingRetries--;
        this.append(rec.key, rec.value, rec.attempt + 1);
      });
    }
  }
}

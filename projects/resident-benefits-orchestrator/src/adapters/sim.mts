import type { CallResult, Clock, ProviderPort } from "../app/ports.mjs";
import type { Service } from "../domain/enrollment.mjs";

/** Virtual clock: a binary heap of timers, so minutes of provider latency run in milliseconds. */
export class VirtualClock implements Clock {
  private heap: { at: number; seq: number; fn: () => void }[] = [];
  private time = 0;
  private seq = 0;

  now() {
    return this.time;
  }

  after(ms: number, fn: () => void) {
    const h = this.heap;
    h.push({ at: this.time + ms, seq: this.seq++, fn });
    let i = h.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (!this.earlier(i, p)) break;
      [h[i], h[p]] = [h[p]!, h[i]!];
      i = p;
    }
  }

  run() {
    const h = this.heap;
    while (h.length) {
      const top = h[0]!;
      const last = h.pop()!;
      if (h.length) {
        h[0] = last;
        let i = 0;
        for (;;) {
          let min = i;
          for (const c of [2 * i + 1, 2 * i + 2]) if (c < h.length && this.earlier(c, min)) min = c;
          if (min === i) break;
          [h[i], h[min]] = [h[min]!, h[i]!];
          i = min;
        }
      }
      this.time = top.at;
      top.fn();
    }
  }

  private earlier(a: number, b: number) {
    const x = this.heap[a]!;
    const y = this.heap[b]!;
    return x.at < y.at || (x.at === y.at && x.seq < y.seq);
  }
}

export function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const LATENCY_MS: Record<Service, number> = {
  internet: 2400,
  "renters-insurance": 900,
  "air-filters": 400,
  "pest-control": 700,
};

export interface Faults {
  outage?: { service: Service; fromMs: number; toMs: number };
  errorRate: number;
  lostReplyRate: number;
}

export class SimProviders implements ProviderPort {
  private done = new Map<string, number>();
  private seen = new Set<string>();
  private attempts = new Map<string, number>();

  constructor(
    private clock: Clock,
    private faults: Faults,
    private seed: number,
  ) {}

  activate(service: Service, key: string, reply: (r: CallResult) => void) {
    // Draws depend only on the request and its attempt number, so both designs meet the same faults.
    const effect = `${service}|${key.split("#")[0]}`;
    const attempt = (this.attempts.get(effect) ?? 0) + 1;
    this.attempts.set(effect, attempt);
    const random = rng(hash(`${this.seed}|${effect}|${attempt}`));
    const latency = Math.round(LATENCY_MS[service] * (0.6 + random() * 0.8));
    const o = this.faults.outage;
    const down = o && o.service === service && this.clock.now() >= o.fromMs && this.clock.now() < o.toMs;
    const failed = random() < this.faults.errorRate;
    const lost = random() < this.faults.lostReplyRate;
    this.clock.after(down ? 200 : latency, () => {
      if (down || failed) return reply("error");
      if (!this.seen.has(key)) {
        this.seen.add(key);
        this.done.set(effect, (this.done.get(effect) ?? 0) + 1);
      }
      reply(lost ? "timeout" : "ok");
    });
  }

  activations() {
    return this.done;
  }
}

export function hash(text: string) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return h >>> 0;
}

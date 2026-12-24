import { NEIGHBOR } from "./catalog.js";
import type { Limits } from "./limits.js";
import { Sandbox, type Outcome } from "./runner.js";

export interface TenantStats {
  sent: number;
  outcomes: Partial<Record<Outcome, number>>;
  okPct: number;
  p50: number;
  p95: number;
  restarts: number;
  /** restarts caused by a request reaching its time limit; the others are crashes */
  timeStops: number;
}

/** the shop's counts so far, updated while the run is going */
export interface ShopLive {
  served: number;
  failed: number;
  total: number;
}

export interface RunResult {
  neighbor: TenantStats;
  noisy: TenantStats;
}

const NEIGHBOR_LIMITS: Limits = { memoryMb: 96, timeoutMs: 1000, concurrency: 4, rps: 100 };
const NEIGHBOR_RPS = 20;

function percentile(sorted: number[], p: number) {
  return sorted.length ? Math.round(sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * p))]) : 0;
}

function drive(box: Sandbox, app: string, rps: number, ms: number, onLive?: (s: ShopLive) => void) {
  const samples: { outcome: Outcome; ms: number }[] = [];
  const pending: Promise<void>[] = [];
  const total = Math.round((rps * ms) / 1000);
  const live: ShopLive = { served: 0, failed: 0, total };
  onLive?.(live);
  const t0 = performance.now();
  const finished = new Promise<void>((resolve) => {
    let n = 0;
    const tick = () => {
      const due = Math.min(total, Math.floor(((performance.now() - t0) / 1000) * rps) + 1);
      while (n < due) {
        // latency counts from when the request was due, so a stalled platform cannot hide its own queue
        const dueAt = t0 + (n * 1000) / rps;
        pending.push(box.call(app, n++).then((outcome) => {
          samples.push({ outcome, ms: performance.now() - dueAt });
          live[outcome === "ok" ? "served" : "failed"]++;
        }));
      }
      if (n >= total) resolve();
      else setTimeout(tick, 5);
    };
    tick();
  });
  return async (): Promise<TenantStats> => {
    await finished;
    await Promise.all(pending);
    const outcomes: TenantStats["outcomes"] = {};
    for (const s of samples) outcomes[s.outcome] = (outcomes[s.outcome] ?? 0) + 1;
    // failed requests stay in the latency figures: the visitor waited for them too
    const times = samples.map((s) => s.ms).sort((a, b) => a - b);
    return {
      sent: samples.length,
      outcomes,
      okPct: samples.length ? Math.round(((outcomes.ok ?? 0) / samples.length) * 1000) / 10 : 0,
      p50: percentile(times, 0.5),
      p95: percentile(times, 0.95),
      restarts: box.restarts,
      timeStops: box.timeStops,
    };
  };
}

/** limits=null: both apps share one process. Otherwise each tenant gets its own limited process. */
export async function runLoad(app: string, rps: number, limits: Limits | null, ms = 4000, onLive?: (s: ShopLive) => void): Promise<RunResult> {
  const noisyBox = new Sandbox(limits);
  const neighborBox = limits ? new Sandbox(NEIGHBOR_LIMITS) : noisyBox;
  try {
    await Promise.all([noisyBox.whenReady(), neighborBox.whenReady()]);
    await neighborBox.call(NEIGHBOR, 0);
    const neighbor = drive(neighborBox, NEIGHBOR, NEIGHBOR_RPS, ms, onLive);
    const noisy = drive(noisyBox, app, rps, ms);
    const [a, b] = await Promise.all([neighbor(), noisy()]);
    return { neighbor: a, noisy: b };
  } finally {
    noisyBox.close();
    neighborBox.close();
  }
}

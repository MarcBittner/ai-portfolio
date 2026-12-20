import { SimulatedPartners } from "./partners.ts";
import { BULKHEAD_LIMIT, makeResilience, runMoveIn } from "./orchestrator.ts";
import { percentile } from "./resilience.ts";
import { TASKS } from "./types.ts";
import type { MoveInOutcome, RunConfig, RunReport } from "./types.ts";

export const MAX_COUNT = 400;
const BUCKETS = [50, 100, 200, 400, 800, 1600];

export function normalize(raw: Partial<RunConfig> | undefined): RunConfig {
  const r = raw ?? {};
  const count = Math.max(1, Math.min(MAX_COUNT, Math.floor(Number(r.count ?? 200)) || 200));
  const outage = r.outage && (TASKS as readonly string[]).includes(r.outage) ? r.outage : "none";
  return {
    count,
    outage,
    lostReply: r.lostReply === true,
    breaker: r.breaker !== false,
    idempotency: r.idempotency !== false,
    seed: Math.floor(Number(r.seed ?? 7)) || 7,
  };
}

export async function runScenario(config: RunConfig): Promise<RunReport> {
  const partners = new SimulatedPartners(config);
  const { bulkheads, breakers } = makeResilience(config.breaker);
  const deps = { partners, breakers, bulkheads, idempotency: config.idempotency };
  const t0 = performance.now();
  const outcomes: MoveInOutcome[] = await Promise.all(
    Array.from({ length: config.count }, (_, i) => runMoveIn(deps, `mv${String(i + 1).padStart(4, "0")}`)),
  );
  const wallMs = performance.now() - t0;
  return summarize(config, outcomes, partners, breakers, bulkheads, wallMs);
}

function summarize(
  config: RunConfig,
  outcomes: MoveInOutcome[],
  partners: SimulatedPartners,
  breakers: ReturnType<typeof makeResilience>["breakers"],
  bulkheads: ReturnType<typeof makeResilience>["bulkheads"],
  wallMs: number,
): RunReport {
  const sorted = outcomes.map((o) => o.ms).sort((a, b) => a - b);
  const all = outcomes.flatMap((o) => o.tasks);
  const completed = outcomes.filter((o) => o.tasks.every((t) => t.status === "done")).length;
  const healthy = all.filter((t) => t.task !== config.outage);
  const healthyDone = healthy.filter((t) => t.status === "done").length;
  const histogram = BUCKETS.map((upTo, i) => ({
    upTo,
    count: sorted.filter((v) => v <= upTo && (i === 0 || v > BUCKETS[i - 1]!)).length,
  }));
  histogram.push({ upTo: Infinity, count: sorted.filter((v) => v > BUCKETS[BUCKETS.length - 1]!).length });
  return {
    config,
    moveIns: outcomes.length,
    completed,
    partial: outcomes.length - completed,
    tasksDone: all.filter((t) => t.status === "done").length,
    tasksDeferred: all.filter((t) => t.status === "deferred").length,
    independentTaskRate: healthy.length ? healthyDone / healthy.length : 1,
    p50: Math.round(percentile(sorted, 0.5)),
    p95: Math.round(percentile(sorted, 0.95)),
    p99: Math.round(percentile(sorted, 0.99)),
    partnerCalls: [...partners.calls.values()].reduce((a, b) => a + b, 0),
    duplicateCharges: partners.duplicateCharges(),
    breakerTrips: breakers ? [...breakers.values()].reduce((a, b) => a + b.trips, 0) : 0,
    shortCircuited: breakers ? [...breakers.values()].reduce((a, b) => a + b.shortCircuited, 0) : 0,
    peakInFlight: Math.max(...[...bulkheads.values()].map((b) => b.peak)),
    inFlightLimit: BULKHEAD_LIMIT,
    wallMs: Math.round(wallMs),
    histogram,
    perPartner: TASKS.map((task) => ({
      task,
      calls: partners.calls.get(task) ?? 0,
      failures: partners.failures.get(task) ?? 0,
      breaker: breakers ? breakers.get(task)!.state : "off",
    })),
  };
}

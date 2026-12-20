import type { Adr, RunReport } from "./types.ts";

export const P95_TARGET_MS = 400;
export const INDEPENDENT_TARGET = 0.99;

export function evaluate(r: RunReport): Adr[] {
  return [
    {
      id: "ADR-1",
      title: "Every partner call carries a stable idempotency key",
      decision: "The key is move-in id plus task, reused on every retry. The partner returns the first result for a repeated key.",
      nfr: "Correctness: a resident is never charged twice",
      target: "0 duplicate charges",
      measured: `${r.duplicateCharges} duplicate charges`,
      met: r.duplicateCharges === 0,
      causedBy: "idempotency off with lost partner replies",
    },
    {
      id: "ADR-2",
      title: "One circuit breaker per partner",
      decision: `After 15 straight failures a partner is skipped for 250 ms and its task is queued for later, instead of every move-in waiting out three timeouts.`,
      nfr: "Latency: p95 move-in time stays bounded when one partner is down",
      target: `p95 <= ${P95_TARGET_MS} ms`,
      measured: `p95 ${r.p95} ms`,
      met: r.p95 <= P95_TARGET_MS,
      causedBy: "breaker off during a partner outage",
    },
    {
      id: "ADR-3",
      title: "Each task of a move-in runs independently",
      decision: "A failing task is deferred on its own. The other four tasks of the same move-in still complete.",
      nfr: "Availability: an outage in one partner does not block the rest",
      target: `>= ${INDEPENDENT_TARGET * 100}% of tasks for healthy partners done`,
      measured: `${(r.independentTaskRate * 100).toFixed(1)}% done`,
      met: r.independentTaskRate >= INDEPENDENT_TARGET,
      causedBy: "not triggered by a toggle; it fails only if the design is changed",
    },
    {
      id: "ADR-4",
      title: "A bulkhead caps concurrent calls per partner",
      decision: `At most ${r.inFlightLimit} calls are in flight to one partner; the rest wait in a queue.`,
      nfr: "Scalability: a burst cannot exhaust a partner's rate limit",
      target: `peak in flight <= ${r.inFlightLimit}`,
      measured: `peak ${r.peakInFlight}`,
      met: r.peakInFlight <= r.inFlightLimit,
      causedBy: "not triggered by a toggle; it fails only if the cap is removed",
    },
  ];
}

import type { TenantStats } from "./load.js";

const OUTCOMES: Record<string, string> = {
  ok: "served", error: "failed", timeout: "timed out", crashed: "lost when the process stopped",
  rate_limited: "rate limited", queue_full: "turned away (queue full)", paused: "held while the app was paused",
};

function lost(okPct: number) {
  if (okPct >= 100) return "none";
  const pct = Math.round(100 - okPct);
  return pct < 1 ? "less than 1%" : `${pct}%`;
}

export function verdict(off: TenantStats, on: TenantStats) {
  return `Without limits the shop lost ${lost(off.okPct)} of its customers' requests. With limits it lost ${lost(on.okPct)}.`;
}

const times = (n: number) => `${n} ${n === 1 ? "time" : "times"}`;

export function noisySummary(s: TenantStats) {
  const crashes = s.restarts - s.timeStops;
  return [
    Object.entries(s.outcomes).map(([k, v]) => `${v} ${OUTCOMES[k]}`).join(", "),
    s.timeStops ? `stopped ${times(s.timeStops)} at its time limit` : "",
    crashes ? `crashed and restarted ${times(crashes)}` : "",
  ].filter(Boolean).join("; ");
}

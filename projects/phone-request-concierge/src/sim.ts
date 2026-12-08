import { Breaker, dispatch, PROVIDERS } from "./dispatch";
import { Service } from "./types";

export const DAY_MIN = 720;
export const N_REQUESTS = 400;
export const SLO = 0.99;
export const OUTAGE = { provider: "rides-a", from: 200, to: 380 };
const BASE_FAIL = 0.03;

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface PolicyResult {
  policy: "single" | "failover";
  total: number; assigned: number; escalated: number; reliability: number;
  p95AssignMin: number; failedAttempts: number;
  byProvider: { id: string; attempts: number; failures: number; failRate: number }[];
  worstWindow: { from: number; to: number; reliability: number };
}

const MIX: [Service, number][] = [["ride", 0.4], ["meal", 0.15], ["medication", 0.15], ["grocery", 0.2], ["home", 0.1]];

export function simulate(policy: "single" | "failover", seed = 7): PolicyResult {
  const r = rng(seed);
  const reqs = Array.from({ length: N_REQUESTS }, () => {
    let x = r(), service: Service = "ride";
    for (const [s, w] of MIX) { if (x < w) { service = s; break; } x -= w; }
    return { at: Math.floor(r() * DAY_MIN), service, wheelchair: service === "ride" && r() < 0.15 };
  }).sort((a, b) => a.at - b.at);
  const coin = rng(seed + 1);
  const breaker = new Breaker();
  const stats = new Map(PROVIDERS.map((p) => [p.id, { attempts: 0, failures: 0 }]));
  let failedAttempts = 0;
  const waits: number[] = [];
  const results = reqs.map((q) => {
    const d = dispatch(q.service, q.wheelchair ? ["wheelchair"] : [], q.at, (id, at) => {
      const down = id === OUTAGE.provider && at >= OUTAGE.from && at < OUTAGE.to;
      const ok = !down && coin() >= BASE_FAIL;
      const s = stats.get(id)!;
      s.attempts++; if (!ok) { s.failures++; failedAttempts++; }
      return ok;
    }, breaker, policy === "failover");
    if (d.outcome === "assigned") waits.push(d.attempts[d.attempts.length - 1].atMin - q.at);
    return { at: q.at, ok: d.outcome === "assigned" };
  });
  const assigned = results.filter((x) => x.ok).length;
  waits.sort((a, b) => a - b);
  const win = (from: number, to: number) => {
    const w = results.filter((x) => x.at >= from && x.at < to);
    return w.length ? w.filter((x) => x.ok).length / w.length : 1;
  };
  let worst = { from: 0, to: 60, reliability: 1 };
  for (let from = 0; from < DAY_MIN; from += 60) {
    const rel = win(from, from + 60);
    if (rel < worst.reliability) worst = { from, to: from + 60, reliability: rel };
  }
  return {
    policy, total: reqs.length, assigned, escalated: reqs.length - assigned,
    reliability: assigned / reqs.length, p95AssignMin: waits[Math.floor(waits.length * 0.95)] ?? 0, failedAttempts,
    byProvider: [...stats].filter(([, s]) => s.attempts).map(([id, s]) => ({ id, ...s, failRate: s.failures / s.attempts })),
    worstWindow: worst,
  };
}

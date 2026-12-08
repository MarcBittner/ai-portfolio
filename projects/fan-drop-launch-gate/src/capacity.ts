export interface Spike { id: string; title: string; story: string; fans: number; windowS: number; pageViewsPerFan: number }
export interface Plan { cacheTtlS: number; shards: number; queue: boolean }
export interface Verdict {
  peakPageRps: number; originRps: number; presaveRps: number; writeCapacityRps: number;
  failedPct: number; delayS: number; cost: number; pass: boolean; reasons: string[];
}

export const LIMITS = {
  burst: 3, presaveShare: 0.4, edgeColos: 25, originRps: 400, shardWps: 1, queueShardWps: 100,
  queueFlushS: 5, maxDelayS: 30, maxTtlS: 60, maxShards: 64,
};

export const SPIKES: Spike[] = [
  { id: "club-night", title: "Club-night announcement", story: "2,000 fans over 10 minutes after a post.", fans: 2_000, windowS: 600, pageViewsPerFan: 3 },
  { id: "album-presave", title: "Album pre-save drop", story: "60,000 fans over 10 minutes when the single is announced.", fans: 60_000, windowS: 600, pageViewsPerFan: 3 },
  { id: "surprise-livestream", title: "Surprise livestream drop", story: "250,000 fans in 5 minutes from a push notification.", fans: 250_000, windowS: 300, pageViewsPerFan: 3 },
];

export const NAIVE: Plan = { cacheTtlS: 0, shards: 1, queue: false };

export function clampPlan(p: { cacheTtlS?: unknown; shards?: unknown; queue?: unknown }): { plan: Plan; problems: string[] } {
  const problems: string[] = [];
  const num = (v: unknown, lo: number, hi: number, name: string, dflt: number) => {
    const n = typeof v === "number" ? v : Number(v);
    if (!Number.isFinite(n)) { problems.push(`${name} missing or not a number, used ${dflt}`); return dflt; }
    const r = Math.round(Math.min(hi, Math.max(lo, n)));
    if (r !== n) problems.push(`${name} ${n} is outside ${lo}..${hi}, clamped to ${r}`);
    return r;
  };
  const plan = {
    cacheTtlS: num(p.cacheTtlS, 0, LIMITS.maxTtlS, "cache_ttl_s", NAIVE.cacheTtlS),
    shards: num(p.shards, 1, LIMITS.maxShards, "shards", NAIVE.shards),
    queue: p.queue === true,
  };
  return { plan, problems };
}

export function evaluate(s: Spike, p: Plan): Verdict {
  const peakPageRps = (s.fans * s.pageViewsPerFan / s.windowS) * LIMITS.burst;
  const presaveRps = (s.fans * LIMITS.presaveShare / s.windowS) * LIMITS.burst;
  const originRps = p.cacheTtlS > 0 ? Math.min(peakPageRps, LIMITS.edgeColos / p.cacheTtlS) : peakPageRps;
  const writeCapacityRps = p.shards * (p.queue ? LIMITS.queueShardWps : LIMITS.shardWps);
  const failedPct = p.queue ? 0 : Math.max(0, 1 - writeCapacityRps / presaveRps) * 100;
  const backlog = p.queue ? s.windowS * Math.max(0, presaveRps / writeCapacityRps - 1) : 0;
  const delayS = p.queue ? LIMITS.queueFlushS + backlog : 0;
  const reasons: string[] = [];
  if (originRps > LIMITS.originRps) reasons.push(`origin gets ${Math.round(originRps)} req/s, limit ${LIMITS.originRps}: cache the drop page at the edge`);
  if (failedPct > 0) reasons.push(`${failedPct.toFixed(0)}% of pre-saves fail: counter documents take about ${LIMITS.shardWps} write/s each, plan gives ${writeCapacityRps}/s for ${presaveRps.toFixed(0)}/s`);
  if (delayS > LIMITS.maxDelayS) reasons.push(`queued pre-saves wait ${delayS.toFixed(0)} s, limit ${LIMITS.maxDelayS} s`);
  if (p.cacheTtlS > LIMITS.maxTtlS) reasons.push("drop page would be stale for too long");
  const cost = p.shards + (p.queue ? 8 : 0) + (p.cacheTtlS > 0 ? 1 : 0);
  return { peakPageRps, originRps, presaveRps, writeCapacityRps, failedPct, delayS, cost, pass: reasons.length === 0, reasons };
}

export function tune(s: Spike): { plan: Plan; verdict: Verdict } | null {
  let best: { plan: Plan; verdict: Verdict } | null = null;
  for (const cacheTtlS of [0, 5, 15, 30, 60]) {
    for (const queue of [false, true]) {
      for (let shards = 1; shards <= LIMITS.maxShards; shards++) {
        const plan = { cacheTtlS, shards, queue };
        const verdict = evaluate(s, plan);
        if (verdict.pass && (!best || verdict.cost < best.verdict.cost)) best = { plan, verdict };
      }
    }
  }
  return best;
}

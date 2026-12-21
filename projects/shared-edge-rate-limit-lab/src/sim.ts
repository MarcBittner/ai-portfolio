import { burn } from "./budget.ts";
import { SingleFlightCache } from "./cache.ts";
import { GlobalLimiter, LocalBuckets, type FailMode } from "./limiter.ts";
import { SharedStore } from "./store.ts";

export function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 2 ** 32;
  };
}

export function limitScenario(nodes = 3, requests = 60) {
  const plan = { ratePerSec: 5, burst: 10 };
  const store = new SharedStore();
  const global = new GlobalLimiter(store, nodes, "closed");
  const locals = Array.from({ length: nodes }, () => new LocalBuckets());
  const rand = rng(7);
  let g = 0;
  let l = 0;
  for (let i = 0; i < requests; i++) {
    const now = i * 10;
    const node = Math.floor(rand() * nodes);
    if (global.check("acme-free", plan, now).allowed) g++;
    if (locals[node].take("acme-free", now, plan.ratePerSec, plan.burst).ok) l++;
  }
  return {
    plan,
    nodes,
    requests,
    windowMs: requests * 10,
    perNodeLimiterAllowed: l,
    globalLimiterAllowed: g,
    maxLegitimate: Math.floor(plan.burst + (plan.ratePerSec * requests * 10) / 1000),
    storeOps: store.ops,
  };
}

export function outageScenario(mode: FailMode, targetPct = 99.99) {
  const nodes = 3;
  const plan = { ratePerSec: 50, burst: 100 };
  const store = new SharedStore();
  const lim = new GlobalLimiter(store, nodes, mode);
  const rps = 100;
  const seconds = 600;
  const outage = [300, 330];
  let total = 0;
  let served = 0;
  let throttled = 0;
  let failed = 0;
  let unmetered = 0;
  for (let s = 0; s < seconds; s++) {
    store.down = s >= outage[0] && s < outage[1];
    for (let r = 0; r < rps; r++) {
      total++;
      const d = lim.check("globex-pro", plan, s * 1000 + r * 10);
      if (d.reason === "limited" || d.reason === "store-down-local" && !d.allowed) throttled++;
      else if (!d.allowed) failed++;
      else {
        served++;
        if (d.reason === "store-down-open") unmetered++;
      }
    }
  }
  return { mode, total, served, throttledByPolicy: throttled, failedBecauseStoreDown: failed, servedWithoutMetering: unmetered, successPct: Math.round((1 - failed / total) * 100000) / 1000, ...burn(failed / rps, targetPct) };
}

export async function cacheScenario() {
  const run = async (singleFlight: boolean) => {
    const c = new SingleFlightCache<string>(1000, (k) => new Promise((r) => setTimeout(() => r(`value:${k}`), 5)), singleFlight);
    await Promise.all(Array.from({ length: 200 }, () => c.get("tenant-config", 0)));
    return c.originCalls;
  };
  return { concurrentRequests: 200, originCallsWithoutSingleFlight: await run(false), originCallsWithSingleFlight: await run(true) };
}

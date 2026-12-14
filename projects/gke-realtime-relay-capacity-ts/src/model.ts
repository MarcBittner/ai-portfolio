export interface Region { name: string; peak: number; zones: number; cpuQuota: number }
export interface Market { name: string; share: number; rtt: Record<string, number> }
export interface Spec {
  title: string;
  regions: Region[];
  markets: Market[];
  p99BudgetMs: number;
  maxSessionSec: number;
  drainSec: number;
  rampPerSec: number;
  podStartSec: number;
  surviveRegionLoss: boolean;
  minReplicasPerZone: number;
}

export const POD_STREAMS = 600;
export const TARGET_UTIL = 0.65;
export const LOSS_UTIL = 0.85;
export const PODS_PER_NODE = 3;
export const NODE_VCPU = 8;
export const NODE_TYPE = "n2-standard-8";
export const RELAY_PROCESS_MS = 14;
export const HPA_SCALE_UP_STEP_PCT = 100;
export const HPA_SYNC_SEC = 15;

export interface RegionPlan {
  region: string; zones: number; peak: number; lossPeak: number;
  steadyPods: number; lossPods: number; minPods: number; maxPods: number;
  nodes: number; vcpu: number; perPodTarget: number;
}
export interface Gate { id: string; title: string; ok: boolean; detail: string }
export interface Plan { regions: RegionPlan[]; gates: Gate[]; latency: { market: string; region: string; rtt: number; p99: number; ok: boolean }[] }

const up = (n: number) => Math.ceil(n - 1e-9);

export function planRegions(s: Spec): RegionPlan[] {
  const total = s.regions.reduce((a, r) => a + r.peak, 0);
  return s.regions.map((r) => {
    const lossShare = s.regions.length > 1 ? s.regions.reduce((worst, lost) => {
      if (lost.name === r.name) return worst;
      const rest = total - lost.peak;
      return Math.max(worst, rest > 0 ? (lost.peak * r.peak) / rest : 0);
    }, 0) : 0;
    const lossPeak = r.peak + lossShare;
    const steadyPods = up(r.peak / (POD_STREAMS * TARGET_UTIL));
    const lossPods = s.surviveRegionLoss ? up(lossPeak / (POD_STREAMS * LOSS_UTIL)) : steadyPods;
    const minPods = Math.max(s.minReplicasPerZone * r.zones, up(steadyPods * 0.4));
    const maxPods = Math.max(steadyPods, lossPods);
    const nodes = up(maxPods / PODS_PER_NODE);
    return { region: r.name, zones: r.zones, peak: r.peak, lossPeak: Math.round(lossPeak), steadyPods, lossPods, minPods, maxPods, nodes, vcpu: nodes * NODE_VCPU, perPodTarget: Math.round(POD_STREAMS * TARGET_UTIL) };
  });
}

export function latencyRows(s: Spec) {
  return s.markets.map((m) => {
    const best = s.regions.map((r) => ({ region: r.name, rtt: m.rtt[r.name] ?? 999 })).sort((a, b) => a.rtt - b.rtt)[0];
    const p99 = Math.round(best.rtt * 1.35 + RELAY_PROCESS_MS);
    return { market: m.name, region: best.region, rtt: best.rtt, p99, ok: p99 <= s.p99BudgetMs };
  });
}

export function buildPlan(s: Spec): Plan {
  const regions = planRegions(s);
  const gates: Gate[] = [];
  const bad = regions.filter((r) => r.zones < 3);
  gates.push({ id: "zones", title: "Every region spans three zones", ok: bad.length === 0, detail: bad.length ? `${bad.map((r) => `${r.region} has ${r.zones}`).join(", ")}: one zone loss would remove at least half the pods` : "pods spread by topology spread constraint across 3 zones" });

  const zoneLoss = regions.filter((r) => r.zones >= 3 && (r.maxPods * (r.zones - 1)) / r.zones * POD_STREAMS * LOSS_UTIL < r.peak);
  gates.push({ id: "zone-loss", title: "A zone loss keeps the region under 85% load", ok: zoneLoss.length === 0, detail: zoneLoss.length ? `${zoneLoss.map((r) => r.region).join(", ")} would saturate with one zone down` : "peak fits on the surviving two zones" });

  const rl = s.regions.length > 1 && s.surviveRegionLoss;
  const short = regions.filter((r) => r.maxPods * POD_STREAMS * LOSS_UTIL < r.lossPeak);
  gates.push({ id: "region-loss", title: "Losing the largest other region is survivable", ok: rl && short.length === 0, detail: !s.surviveRegionLoss ? "plan is sized for steady state only; a region loss drops sessions" : s.regions.length < 2 ? "a single region cannot fail over" : "survivors absorb the lost region's peak at 85% load" });

  const lat = latencyRows(s);
  const slow = lat.filter((l) => !l.ok);
  gates.push({ id: "latency", title: `p99 media path under ${s.p99BudgetMs} ms for every market`, ok: slow.length === 0, detail: slow.length ? slow.map((l) => `${l.market} to ${l.region}: ${l.p99} ms`).join("; ") : `worst market ${Math.max(...lat.map((l) => l.p99))} ms (1.35x RTT for jitter plus ${RELAY_PROCESS_MS} ms relay)` });

  const need = s.maxSessionSec;
  gates.push({ id: "drain", title: "Rolling update drains live sessions", ok: s.drainSec >= Math.min(need, 600) && s.drainSec <= 900, detail: s.drainSec < Math.min(need, 600) ? `terminationGracePeriodSeconds ${s.drainSec} is shorter than the ${Math.min(need, 600)} s drain a session needs; sessions are cut on every deploy` : s.drainSec > 900 ? "a drain over 900 s stalls node upgrades" : `grace ${s.drainSec} s; pod stops accepting new sessions first, then waits` });

  const lag = HPA_SYNC_SEC + s.podStartSec;
  const burst = s.rampPerSec * lag;
  const worstHead = Math.min(...regions.map((r) => r.steadyPods * POD_STREAMS * LOSS_UTIL - r.peak));
  gates.push({ id: "ramp", title: "Autoscaling keeps up with the spike", ok: burst <= worstHead, detail: `ramp ${s.rampPerSec}/s over ${lag} s (HPA sync ${HPA_SYNC_SEC} s + pod start ${s.podStartSec} s) adds ${Math.round(burst)} streams before new pods serve; smallest region buffer below 85% load ${Math.round(worstHead)}` });

  const quotaOver = regions.map((r, i) => ({ r, q: s.regions[i].cpuQuota })).filter((x) => x.r.vcpu > x.q);
  gates.push({ id: "quota", title: "Node pool fits the regional CPU quota", ok: quotaOver.length === 0, detail: quotaOver.length ? quotaOver.map((x) => `${x.r.region} needs ${x.r.vcpu} vCPU, quota ${x.q}`).join("; ") : "all regions inside quota" });

  return { regions, gates, latency: lat };
}

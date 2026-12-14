import { HPA_SYNC_SEC, LOSS_UTIL, POD_STREAMS, TARGET_UTIL, type RegionPlan, type Spec } from "./model.js";

export interface Tick { t: number; streams: number; ready: number; pending: number; util: number; saturated: boolean }

export function spike(r: RegionPlan, s: Spec, surge: number, seconds = 300): Tick[] {
  const start = r.minPods * POD_STREAMS * 0.5;
  const out: Tick[] = [];
  let ready = r.minPods;
  const starting: { at: number; n: number }[] = [];
  let pods = r.minPods;
  for (let t = 0; t <= seconds; t += 15) {
    const streams = start + s.rampPerSec * Math.min(t, surge);
    for (const p of starting.filter((x) => x.at <= t)) ready += p.n;
    for (let i = starting.length - 1; i >= 0; i--) if (starting[i].at <= t) starting.splice(i, 1);
    const util = streams / (ready * POD_STREAMS);
    if (t % HPA_SYNC_SEC === 0) {
      const want = Math.min(r.maxPods, Math.ceil(streams / (POD_STREAMS * TARGET_UTIL)));
      const add = Math.min(Math.max(want - pods, 0), pods);
      if (add > 0) { starting.push({ at: t + s.podStartSec, n: add }); pods += add; }
    }
    out.push({ t, streams: Math.round(streams), ready, pending: pods - ready, util: Math.round(util * 100) / 100, saturated: util > LOSS_UTIL });
  }
  return out;
}

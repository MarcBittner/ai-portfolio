import type { Workload } from "./model";
import { cores } from "./quantity";
import type { Loss, State } from "./schedule";

export type Code = "zone-loss" | "spot-loss" | "phi-in-transit" | "phi-isolation" | "memory" | "memory-request" | "cpu" | "hpa-max" | "no-room";
export interface Finding { code: Code; level: "hold" | "warn"; workload: string; size: number; text: string }

export const MEMORY_MARGIN = 1.1;
const pods = (n: number) => `${n} ${n === 1 ? "pod" : "pods"}`;
const mib = (n: number) => (n >= 1024 ? `${Number((n / 1024).toFixed(1))} GiB` : `${Math.round(n)} MiB`);

export function check(st: State, events: Loss[]): Finding[] {
  const out: Finding[] = [];
  const hold = (code: Code, workload: string, size: number, text: string) => out.push({ code, level: "hold", workload, size, text });

  for (const kind of ["zone", "spot"] as const) {
    const worst = new Map<string, { gap: number; text: string }>();
    for (const e of events.filter((x) => x.kind === kind)) {
      for (const s of e.short) {
        const gap = s.needed - s.up;
        if (gap <= (worst.get(s.workload)?.gap ?? 0)) continue;
        const w = st.workloads.find((x) => x.key === s.workload)!;
        const source = w.budget ? "its disruption budget asks for" : w.hasDisk ? "it needs for a majority" : "it runs today";
        worst.set(s.workload, { gap, text: `If ${kind === "zone" ? `zone ${e.name} is lost` : "Spot capacity is reclaimed"}, ${s.workload} can be left with ${s.up} of the ${pods(s.needed)} ${source}, because no node left has room for another pod of ${cores(w.cpu)}.` });
      }
    }
    for (const [w, x] of worst) hold(`${kind}-loss`, w, x.gap, x.text);
  }

  const stray = new Map<Workload, number>();
  for (const s of st.slots) for (const p of s.pods) if (st.phiPool && p.w.phi !== s.node.phi) stray.set(p.w, (stray.get(p.w) ?? 0) + 1);
  for (const [w, n] of stray) {
    hold("phi-isolation", w.key, n, w.phi
      ? `${pods(n)} of ${w.key} handle PHI but run on nodes that are not set aside for PHI.`
      : `${pods(n)} of ${w.key} handle no PHI but share nodes with workloads that do. House rule behind access control, 45 CFR 164.312(a)(1).`);
  }

  for (const w of st.workloads) {
    if (w.phi && !w.proxy) hold("phi-in-transit", w.key, 1, `${w.key} handles PHI. With no Istio sidecar, the service mesh does not encrypt its traffic with mutual TLS. Transmission security, 45 CFR 164.312(e)(1).`);
    if (w.hpa && w.hpa.wanted > w.hpa.max) hold("hpa-max", w.key, w.hpa.wanted, `${w.key} would need ${w.hpa.wanted} pods in the busy hour, but its autoscaler stops at ${w.hpa.max}.`);
    if (!w.usage || !w.replicas) continue;
    const { peakMem, busyCpu } = w.usage;
    if (w.memLimit < peakMem * MEMORY_MARGIN) hold("memory", w.key, peakMem / w.memLimit, `${w.key} peaked at ${mib(peakMem)} a pod and the limit would be ${mib(w.memLimit)}. ${w.memLimit < peakMem ? "It is killed at the next peak." : "That leaves less than 10% spare."}`);
    else if (w.mem < peakMem) out.push({ code: "memory-request", level: "warn", workload: w.key, size: peakMem / Math.max(1, w.mem), text: `${w.key} peaks above its memory request, so it is evicted early when a node runs short.` });
    const each = busyCpu / w.replicas;
    if (each > w.cpu + 1) hold("cpu", w.key, each / Math.max(1, w.cpu), `${w.key} uses ${Math.round(each)}m a pod in the busy hour and would request only ${Math.round(w.cpu)}m, so it slows down when its node is busy.`);
  }

  const stuck = new Map<string, number>();
  for (const p of st.unplaced) stuck.set(p.w.key, (stuck.get(p.w.key) ?? 0) + 1);
  for (const [w, n] of stuck) hold("no-room", w, n, `${pods(n)} of ${w} cannot be scheduled: no kind of node in this cluster fits them.`);
  return out;
}

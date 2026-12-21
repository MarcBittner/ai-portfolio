import { readFileSync } from "node:fs";
import { parseAllDocuments } from "yaml";

export type Check = { ok: boolean; rule: string; detail: string };

export const ASSUMPTIONS = { eventsPerPodPerSecond: 40, pgMaxConnections: 100, poolPerPod: 5 };

export const loadManifests = (file = "k8s/platform.yaml"): any[] =>
  parseAllDocuments(readFileSync(file, "utf8")).map((d) => d.toJS());

export function checkManifests(docs: any[]): Check[] {
  const by = (kind: string) => docs.find((d) => d?.kind === kind);
  const dep = by("Deployment"), hpa = by("HorizontalPodAutoscaler"), pdb = by("PodDisruptionBudget");
  const c = dep?.spec?.template?.spec?.containers?.[0] ?? {};
  const out: Check[] = [];
  const add = (ok: boolean, rule: string, detail: string) => out.push({ ok, rule, detail });
  add(!!dep && !!hpa && !!pdb && !!by("Service"), "all four objects present", "Deployment, Service, HorizontalPodAutoscaler and PodDisruptionBudget");
  add(dep?.spec?.strategy?.rollingUpdate?.maxUnavailable === 0, "zero-downtime rollout", `maxUnavailable is ${dep?.spec?.strategy?.rollingUpdate?.maxUnavailable}`);
  add(!!c.readinessProbe && !!c.livenessProbe, "readiness and liveness probes", c.readinessProbe ? "both set" : "readiness probe missing");
  add(!!c.resources?.requests?.cpu && !!c.resources?.limits?.memory, "CPU request and memory limit", "the autoscaler needs the request, the node needs the limit");
  add(!c.resources?.limits?.cpu, "no CPU limit", "a CPU limit throttles bursts during a backlog drain");
  add(hpa?.spec?.minReplicas >= 2, "survives one pod loss", `HPA minReplicas ${hpa?.spec?.minReplicas}`);
  add(pdb?.spec?.minAvailable < hpa?.spec?.minReplicas, "disruption budget can be met", `minAvailable ${pdb?.spec?.minAvailable} < minReplicas ${hpa?.spec?.minReplicas}`);
  const conns = (hpa?.spec?.maxReplicas ?? 0) * ASSUMPTIONS.poolPerPod;
  add(conns <= ASSUMPTIONS.pgMaxConnections * 0.8, "PostgreSQL connection budget", `${hpa?.spec?.maxReplicas} pods x ${ASSUMPTIONS.poolPerPod} connections = ${conns} of ${ASSUMPTIONS.pgMaxConnections * 0.8} usable`);
  const secret = c.env?.some((e: any) => e.valueFrom?.secretKeyRef);
  add(!!secret && !c.env?.some((e: any) => typeof e.value === "string" && /postgres(ql)?:\/\//.test(e.value)), "database URL from a Secret", "no credential in the manifest");
  return out;
}

export function capacity(docs: any[], eventsPerSecond: number) {
  const hpa = docs.find((d) => d?.kind === "HorizontalPodAutoscaler").spec;
  const target = hpa.metrics[0].resource.target.averageUtilization / 100;
  const wanted = Math.max(1, Math.ceil(eventsPerSecond / (ASSUMPTIONS.eventsPerPodPerSecond * target)));
  const pods = Math.min(hpa.maxReplicas, Math.max(hpa.minReplicas, wanted));
  return {
    eventsPerSecond, wanted, pods, min: hpa.minReplicas, max: hpa.maxReplicas,
    saturated: wanted > hpa.maxReplicas,
    maxSustainable: Math.floor(hpa.maxReplicas * ASSUMPTIONS.eventsPerPodPerSecond * target),
    connections: pods * ASSUMPTIONS.poolPerPod,
  };
}

import type { Price, Usage } from "./input";
import type { Obj } from "./patch";
import { cpu, InputError, mem } from "./quantity";

export const ZONE = "topology.kubernetes.io/zone";
const HOST = "kubernetes.io/hostname";
const TYPE = "node.kubernetes.io/instance-type";
const SPOT_LABELS: [string, string][] = [
  ["karpenter.sh/capacity-type", "spot"], ["eks.amazonaws.com/capacityType", "SPOT"], ["kubernetes.azure.com/scalesetpriority", "spot"],
];

/** Above this the page would freeze. A node pool with its workloads is a sensible piece to check at once. */
const MAX_NODES = 40;
const MAX_PODS = 800;

export interface Node {
  name: string; zone: string; type: string; spot: boolean; price: number; phi: boolean;
  cpu: number; mem: number; pods: number;
  labels: Record<string, string>; taints: Obj[];
  /** Nodes with the same shape share this, so a new node can be modelled on an existing one. */
  shape: string;
}
export interface Budget { name: string; namespace: string; healthy: number }
export interface Container { name: string; cpu: number; mem: number; limit: number }
export interface Workload {
  key: string; kind: string; namespace: string; name: string; labels: Record<string, string>;
  replicas: number; hpa: { name: string; target: number; max: number; wanted: number } | null;
  cpu: number; mem: number; memLimit: number; proxy: { cpu: number; mem: number } | null; containers: Container[];
  priority: number; critical: boolean; phi: boolean; hasDisk: boolean; pinned: boolean;
  spec: Obj; budget: Budget | null; needed: number; usage: Usage | null;
}
export interface Model { nodes: Node[]; workloads: Workload[]; daemons: { spec: Obj; cpu: number; mem: number }[]; warnings: string[] }
export interface Settings { prices: Map<string, Price>; usage: Map<string, Usage>; criticalLabel: string; phiLabel: string }

export function matches(selector: Obj | undefined, labels: Record<string, string>): boolean {
  if (!selector) return false;
  const byLabel = Object.entries(selector.matchLabels ?? {}).every(([k, v]) => labels[k] === String(v));
  return byLabel && (selector.matchExpressions ?? []).every((e: Obj) => expression(e, labels));
}

function expression(e: Obj, labels: Record<string, string>): boolean {
  const v = labels[e.key];
  switch (e.operator) {
    case "In": return v !== undefined && e.values.map(String).includes(v);
    case "NotIn": return v === undefined || !e.values.map(String).includes(v);
    case "Exists": return v !== undefined;
    case "DoesNotExist": return v === undefined;
    case "Gt": return Number(v) > Number(e.values[0]);
    case "Lt": return Number(v) < Number(e.values[0]);
    default: throw new InputError(`The selector operator ${e.operator} is not known`);
  }
}

/** Node selector and required node affinity. */
export function wantsNode(spec: Obj, node: Node): boolean {
  if (!Object.entries(spec.nodeSelector ?? {}).every(([k, v]) => node.labels[k] === String(v))) return false;
  const terms = spec.affinity?.nodeAffinity?.requiredDuringSchedulingIgnoredDuringExecution?.nodeSelectorTerms;
  return !terms || terms.some((t: Obj) => (t.matchExpressions ?? []).every((e: Obj) => expression(e, node.labels)));
}

export function tolerates(spec: Obj, node: Node): boolean {
  return node.taints.every((t) => t.effect === "PreferNoSchedule" || (spec.tolerations ?? []).some((o: Obj) =>
    (!o.effect || o.effect === t.effect) && (!o.key ? o.operator === "Exists" : o.key === t.key) &&
    (o.operator === "Exists" || String(o.value ?? "") === String(t.value ?? ""))));
}

function strings(o: Obj | undefined): Record<string, string> {
  return Object.fromEntries(Object.entries(o ?? {}).map(([k, v]) => [k, String(v)]));
}

function hasLabel(labels: Record<string, string>, label: string): boolean {
  const [k, v] = label.split("=");
  return v === undefined ? k in labels : labels[k] === v;
}

function toNode(d: Obj, s: Settings): Node {
  const labels = strings(d.metadata.labels);
  const a = d.status?.allocatable;
  const [zone, type] = [labels[ZONE], labels[TYPE] ?? "unknown"];
  if (!zone) throw new InputError(`Node ${d.metadata.name} has no ${ZONE} label`);
  if (!a?.cpu || !a.memory) throw new InputError(`Node ${d.metadata.name} has no status.allocatable`);
  const spot = SPOT_LABELS.some(([k, v]) => labels[k] === v);
  const p = s.prices.get(type);
  const price = spot ? p?.spot : p?.onDemand;
  if (price === undefined || price === null) throw new InputError(`Price file: add a ${spot ? "Spot" : "on-demand"} price for ${type} (node ${d.metadata.name})`);
  const taints: Obj[] = d.spec?.taints ?? [];
  const { [HOST]: _h, [ZONE]: _z, ...rest } = labels;
  if (!Array.isArray(taints)) throw new InputError(`Node ${d.metadata.name}: spec.taints must be a list`);
  const size = [cpu(a.cpu), mem(a.memory), Number(a.pods ?? 110)];
  return {
    name: d.metadata.name, zone, type, spot, price, phi: hasLabel(labels, s.phiLabel), cpu: size[0], mem: size[1], pods: size[2],
    labels: { ...labels, [HOST]: d.metadata.name }, taints, shape: JSON.stringify([rest, taints, type]),
  };
}

function toContainers(spec: Obj, where: string): { containers: Container[]; cpu: number; mem: number } {
  const read = (c: Obj): Container => {
    const [r, l] = [c.resources?.requests ?? {}, c.resources?.limits ?? {}];
    // Kubernetes copies a limit into a missing request.
    return { name: c.name, cpu: cpu(r.cpu ?? l.cpu ?? 0), mem: mem(r.memory ?? l.memory ?? 0), limit: l.memory === undefined ? Infinity : mem(l.memory) };
  };
  if (!Array.isArray(spec.containers) || !spec.containers.length) throw new InputError(`${where} has no containers`);
  const init: Obj[] = spec.initContainers ?? [];
  const containers = [...init.filter((c) => c.restartPolicy === "Always"), ...spec.containers].map(read);
  const once = init.filter((c) => c.restartPolicy !== "Always").map(read);
  const total = (k: "cpu" | "mem") => Math.max(containers.reduce((n, c) => n + c[k], 0), ...once.map((c) => c[k]));
  return { containers, cpu: total("cpu"), mem: total("mem") };
}

/** Istio adds a proxy container at admission, so its request is not in the manifest. These are its defaults. */
function sidecar(template: Obj, nsLabels: Record<string, string>) {
  const [labels, ann] = [strings(template.metadata?.labels), strings(template.metadata?.annotations)];
  const own = labels["sidecar.istio.io/inject"] ?? ann["sidecar.istio.io/inject"];
  const on = own ? own === "true" : nsLabels["istio-injection"] === "enabled" || "istio.io/rev" in nsLabels;
  return on ? { cpu: cpu(ann["sidecar.istio.io/proxyCPU"] ?? "100m"), mem: mem(ann["sidecar.istio.io/proxyMemory"] ?? "128Mi") } : null;
}

const share = (v: unknown, of: number) => (String(v).endsWith("%") ? Math.ceil((parseFloat(String(v)) / 100) * of) : Number(v));

/** Reads one object, and names it when a field has a shape the reader did not expect. */
function reading<T>(d: Obj, read: (d: Obj) => T): T {
  try {
    return read(d);
  } catch (e) {
    if (e instanceof InputError) throw e;
    const { name, namespace } = d.metadata;
    throw new InputError(`${d.kind} ${namespace ? `${namespace}/` : ""}${name}: a field is missing or has the wrong type`);
  }
}

export function buildModel(docs: Obj[], s: Settings): Model {
  const kind = (k: string) => docs.filter((d) => d.kind === k);
  const warnings: string[] = [];
  const nodes = kind("Node").map((d) => reading(d, (x) => toNode(x, s)));
  if (!nodes.length) throw new InputError("Cluster file: there is no Node. Export with: kubectl get nodes,deploy,sts,ds,hpa,pdb,pc,ns -A -o yaml");
  if (nodes.length > MAX_NODES) throw new InputError(`Cluster file: ${nodes.length} nodes, the limit is ${MAX_NODES}. Check one node pool and its workloads at a time.`);
  const nsLabels = new Map(kind("Namespace").map((d) => [d.metadata.name, strings(d.metadata.labels)]));
  const priorities = new Map(kind("PriorityClass").map((d) => [d.metadata.name, Number(d.value)]));
  const defaultPriority = Number(kind("PriorityClass").find((d) => d.globalDefault)?.value ?? 0);

  const workloads = docs.filter((d) => ["Deployment", "StatefulSet"].includes(d.kind)).map((o) => reading(o, (d): Workload => {
    const { name, namespace = "default" } = d.metadata;
    const key = `${namespace}/${name}`;
    const template = d.spec?.template ?? {};
    const spec = template.spec ?? {};
    const labels = strings(template.metadata?.labels);
    const size = toContainers(spec, `${d.kind} ${key}`);
    const proxy = sidecar(template, nsLabels.get(namespace) ?? {});
    const usage = s.usage.get(key) ?? null;
    const podCpu = size.cpu + (proxy?.cpu ?? 0);

    let replicas = Number(d.spec.replicas ?? 1);
    if (!Number.isInteger(replicas) || replicas < 0 || replicas > 500) throw new InputError(`${d.kind} ${key}: replicas must be a whole number from 0 to 500`);
    let hpa: Workload["hpa"] = null;
    const h = kind("HorizontalPodAutoscaler").find((x) => (x.metadata.namespace ?? "default") === namespace && x.spec?.scaleTargetRef?.kind === d.kind && x.spec.scaleTargetRef.name === name);
    const target = h?.spec.metrics?.find((m: Obj) => m.resource?.name === "cpu")?.resource.target?.averageUtilization;
    if (h && !(target > 0 && usage && podCpu)) warnings.push(`${key} has an autoscaler this check cannot follow (it needs a CPU utilisation target, a CPU request and a usage row), so its replica count is taken as fixed.`);
    else if (h && usage) {
      const [min, max] = [Number(h.spec.minReplicas ?? 1), Math.min(500, Number(h.spec.maxReplicas))];
      const wanted = Math.ceil(Number((usage.busyCpu / ((podCpu * target) / 100)).toFixed(6)));
      hpa = { name: h.metadata.name, target, max, wanted };
      replicas = Math.min(max, Math.max(min, wanted));
    }

    const p = kind("PodDisruptionBudget").find((x) => (x.metadata.namespace ?? "default") === namespace && matches(x.spec?.selector, labels));
    const healthy = !p ? 0 : p.spec.minAvailable !== undefined ? share(p.spec.minAvailable, replicas) : replicas - share(p.spec.maxUnavailable ?? 1, replicas);
    const hasDisk = (d.spec.volumeClaimTemplates ?? []).length > 0;
    return {
      key, kind: d.kind, namespace, name, labels, replicas, hpa, containers: size.containers, proxy, usage, spec, hasDisk,
      cpu: podCpu, mem: size.mem + (proxy?.mem ?? 0), memLimit: size.containers.reduce((n, c) => n + c.limit, 0),
      priority: spec.priorityClassName ? priorities.get(spec.priorityClassName) ?? defaultPriority : defaultPriority,
      critical: hasLabel(labels, s.criticalLabel), phi: hasLabel(labels, s.phiLabel),
      pinned: strings(template.metadata?.annotations)["karpenter.sh/do-not-disrupt"] === "true",
      budget: p ? { name: p.metadata.name, namespace, healthy } : null,
      needed: p ? Math.min(healthy, replicas) : hasDisk ? Math.floor(replicas / 2) + 1 : replicas,
    };
  }));
  if (!workloads.length) throw new InputError("Cluster file: there is no Deployment or StatefulSet");
  const pods = workloads.reduce((n, w) => n + w.replicas, 0);
  if (pods > MAX_PODS) throw new InputError(`Cluster file: ${pods} pods, the limit is ${MAX_PODS}. Check one node pool and its workloads at a time.`);
  if (!workloads.some((w) => w.critical)) warnings.push(`No workload carries the label ${s.criticalLabel}, so the zone and Spot loss checks protect nothing. Set the label your team uses.`);
  if (!workloads.some((w) => w.phi)) warnings.push(`No workload carries the label ${s.phiLabel}, so the PHI rules check nothing.`);
  else if (!nodes.some((n) => n.phi)) warnings.push(`No node carries the label ${s.phiLabel}, so PHI isolation between nodes is not checked.`);
  const noUsage = workloads.filter((w) => !w.usage).map((w) => w.key);
  if (noUsage.length) warnings.push(`No usage row for ${noUsage.slice(0, 4).join(", ")}${noUsage.length > 4 ? ` and ${noUsage.length - 4} more` : ""}: CPU and memory limits are not checked there.`);
  const daemons = kind("DaemonSet").map((o) => reading(o, (d) => ({ spec: d.spec.template.spec, ...toContainers(d.spec.template.spec, `DaemonSet ${d.metadata.name}`) })));
  return { nodes, workloads, daemons, warnings };
}

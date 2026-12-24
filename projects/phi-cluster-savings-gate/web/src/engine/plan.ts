import { check, type Finding } from "./checks";
import { HOURS, hourlyBill } from "./cost";
import { parseCluster, parsePrices, parseUsage, type Proposal } from "./input";
import { buildModel, type Settings, type Workload } from "./model";
import { applyPatches, mergePatch, type Obj, refOf } from "./patch";
import { cores, InputError, messageOf, usd } from "./quantity";
import { losses, settle, type Loss, type State } from "./schedule";

export interface Inputs {
  cluster: string; usage: string; prices: string; proposals: string;
  commitment: number; discount: number; days: number; criticalLabel: string; phiLabel: string;
}
export interface Prepared {
  docs: Obj[]; settings: Settings; commitment: number; discount: number;
  today: State & { nodes: State["slots"][number]["node"][] }; todayLosses: Loss[]; todayFindings: Finding[]; warnings: string[];
  /** What the listed nodes cost now, before any idle node is removed. */
  billNow: number; bill: number;
  /** The part of the bill a cut can reach before the commitment ends. */
  reachable: number;
}
export interface Evaluation {
  before: State; after: State; losses: Loss[]; findings: Finding[]; bill: number; saving: number;
  removed: string[]; added: string[]; why: string; verdict: "ship" | "hold" | "nothing";
}

const HPA_TARGET = 80;
const CPU_SPARE = 1.25;
const MEMORY_SPARE = 1.2;
const step = (n: number, by: number) => Math.ceil(n / by - 1e-9) * by;

function monthly(nodes: { price: number; spot: boolean }[], commitment: number, discount: number): number {
  const sum = (spot: boolean) => nodes.filter((n) => n.spot === spot).reduce((t, n) => t + n.price, 0);
  return hourlyBill(sum(false), sum(true), commitment, discount) * HOURS;
}

export function prepare(i: Inputs): Prepared {
  if (!(i.commitment >= 0)) throw new InputError("The hourly commitment must be a number of dollars, 0 or more");
  if (!(i.discount >= 0 && i.discount < 1)) throw new InputError("The commitment discount must be from 0% to under 100%");
  const settings: Settings = { prices: parsePrices(i.prices), usage: parseUsage(i.usage), criticalLabel: i.criticalLabel.trim(), phiLabel: i.phiLabel.trim() };
  if (!settings.criticalLabel || !settings.phiLabel) throw new InputError("Name the label that marks critical workloads and the one that marks PHI");
  const docs = parseCluster(i.cluster);
  const model = buildModel(docs, settings);
  const today = settle(model);
  const todayLosses = losses(today);
  const warnings = [...model.warnings];
  if (today.removed.length) warnings.push(`${today.removed.map((n) => n.name).join(", ")} could be drained today without any change. That is not counted as a saving of the changes below.`);
  const known = new Set(model.workloads.map((w) => w.key));
  const unknown = [...settings.usage.keys()].filter((k) => !known.has(k));
  if (unknown.length) warnings.push(`The usage file names ${unknown.join(", ")}, which the cluster file does not have.`);
  return {
    docs, settings, commitment: i.commitment, discount: i.discount, warnings,
    today: { ...today, nodes: today.slots.map((s) => s.node) }, todayLosses, todayFindings: check(today, todayLosses),
    billNow: monthly(model.nodes, i.commitment, i.discount),
    bill: monthly(today.slots.map((s) => s.node), i.commitment, i.discount),
    reachable: Math.max(0, monthly(today.slots.map((s) => s.node), i.commitment, i.discount) - i.commitment * HOURS),
  };
}

function apply(p: Prepared, proposals: Proposal[]): { after: State; bill: number } {
  const after = settle(buildModel(applyPatches(p.docs, proposals.flatMap((x) => x.patches)), p.settings));
  return { after, bill: monthly(after.slots.map((s) => s.node), p.commitment, p.discount) };
}

export function evaluate(p: Prepared, proposals: Proposal[], { after, bill } = apply(p, proposals)): Evaluation {
  const events = losses(after);
  const findings = check(after, events).filter((f) => {
    const old = p.todayFindings.find((t) => t.code === f.code && t.workload === f.workload);
    return !old || f.size > old.size + 1e-9;
  });
  const names = (s: State) => new Set(s.slots.map((x) => x.node.name));
  const [was, is] = [names(p.today), names(after)];
  const e = {
    before: p.today as State, after, losses: events, findings, bill, saving: p.bill - bill,
    removed: [...was].filter((n) => !is.has(n)), added: [...is].filter((n) => !was.has(n)),
  };
  const held = findings.some((f) => f.level === "hold");
  return { ...e, why: explain(p, e), verdict: held ? "hold" : e.saving > 0.5 ? "ship" : "nothing" };
}

const dayText = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;
const nodesText = (n: number) => `${n} ${n === 1 ? "node" : "nodes"}`;

function explain(p: Prepared, e: Omit<Evaluation, "why" | "verdict">): string {
  const nodes = new Map([...p.today.slots, ...e.after.slots].map((s) => [s.node.name, s.node]));
  const list = (names: string[]) => names.reduce((n, x) => n + nodes.get(x)!.price, 0) * HOURS;
  const net = list(e.removed) - list(e.added);
  const parts: string[] = [];
  for (const w of e.after.workloads) {
    const old = p.today.workloads.find((x) => x.key === w.key);
    if (old && w.hpa && w.replicas > old.replicas) parts.push(`The autoscaler moves ${w.key} from ${old.replicas} to ${w.replicas} pods, because each pod is now smaller for the same load.`);
  }
  if (e.removed.length) parts.push(`${nodesText(e.removed.length)} can be drained and removed: ${e.removed.join(", ")}.`);
  if (e.added.length) parts.push(`${nodesText(e.added.length)} must be added.`);
  if (net > e.saving + 1) parts.push(`The list price drops ${usd(net)}, but ${usd(net - e.saving)} of that is already committed and is paid anyway.`);
  const blockers = new Map(e.after.blocked.map((b) => [b.workload.key, b.by]));
  if (blockers.size) parts.push(`${nodesText(e.after.blocked.length)} ${e.after.blocked.length === 1 ? "has" : "have"} few enough pods to go, but ${[...blockers].map(([w, by]) => `${w} cannot be evicted (${by})`).join(" and ")}.`);
  if (!e.removed.length && !e.added.length && !blockers.size) {
    const asked = (s: State) => s.workloads.reduce((n, w) => n + w.cpu * w.replicas, 0);
    const freed = asked(p.today) - asked(e.after);
    parts.push(freed > 0.5 ? `It frees ${cores(freed)}, but the pods left still need every node, so the bill stays the same.` : "No node is freed, so the bill stays the same.");
  }
  return parts.join(" ");
}

// --- repairs -------------------------------------------------------------

function sizePatch(w: Workload, need: { cpu?: number; mem?: number }): Obj {
  const main = [...w.containers].sort((a, b) => b.cpu - a.cpu)[0];
  const others = (k: "cpu" | "mem") => w.containers.filter((c) => c !== main).reduce((n, c) => n + c[k], 0);
  const requests: Obj = {};
  const resources: Obj = { requests };
  if (need.cpu) requests.cpu = `${Math.max(50, step(need.cpu - others("cpu") - (w.proxy?.cpu ?? 0), 50))}m`;
  if (need.mem) {
    requests.memory = `${step(need.mem - others("mem"), 8)}Mi`;
    resources.limits = { memory: requests.memory };
  }
  return { kind: w.kind, metadata: { name: w.name, namespace: w.namespace }, spec: { template: { spec: { containers: [{ name: main.name, resources }] } } } };
}

const autoscalerPatch = (w: Workload) => ({
  kind: "HorizontalPodAutoscaler", metadata: { name: w.hpa!.name, namespace: w.namespace },
  spec: { metrics: [{ type: "Resource", resource: { name: "cpu", target: { type: "Utilization", averageUtilization: HPA_TARGET } } }] },
});

/** A repair for what this change does wrong by itself, or null when only a different choice helps. */
export function fixFor(p: Prepared, change: Proposal): { proposal: Proposal; note: string } | null {
  const e = evaluate(p, [change]);
  const extra: Obj[] = [];
  const notes: string[] = [];
  for (const w of e.after.workloads) {
    const old = p.today.workloads.find((x) => x.key === w.key)!;
    const has = (c: string) => e.findings.some((f) => f.code === c && f.workload === w.key);
    if (w.hpa && old.hpa && old.hpa.target < HPA_TARGET && w.replicas > old.replicas) {
      extra.push(autoscalerPatch(w), sizePatch(w, { cpu: (old.cpu * old.hpa.target) / HPA_TARGET }));
      notes.push(`Raise the autoscaler target of ${w.key} from ${old.hpa.target}% to ${HPA_TARGET}% and cut the request only as far as keeps ${old.replicas} pods.`);
    } else if (has("cpu")) {
      extra.push(sizePatch(w, { cpu: (w.usage!.busyCpu / w.replicas) * CPU_SPARE }));
      notes.push(`Give ${w.key} its busy-hour CPU plus 25%.`);
    }
    if (has("memory")) {
      extra.push(sizePatch(w, { mem: w.usage!.peakMem * MEMORY_SPARE }));
      notes.push(`Set the memory of ${w.key} to its measured peak plus 20%.`);
    }
    if (has("phi-in-transit")) {
      const half = Math.max(50, step((old.proxy?.cpu ?? 100) / 2, 50));
      extra.push({ kind: w.kind, metadata: { name: w.name, namespace: w.namespace }, spec: { template: { metadata: { labels: { "sidecar.istio.io/inject": "true" }, annotations: { "sidecar.istio.io/inject": "true", "sidecar.istio.io/proxyCPU": `${half}m` } } } } });
      notes.push(`Keep ${w.key} in the mesh and cut the sidecar's CPU request to ${half}m instead.`);
    }
  }
  for (const b of new Map(e.after.blocked.map((x) => [x.workload.key, x])).values()) {
    if (!b.budget || b.workload.replicas < 2) continue;
    extra.push({ kind: "PodDisruptionBudget", metadata: { name: b.budget, namespace: b.workload.namespace }, spec: { minAvailable: null, maxUnavailable: 1 } });
    notes.push(`Let the disruption budget of ${b.workload.key} give up one pod at a time, so its node can drain.`);
  }
  if (!extra.length) return null;
  const merged = new Map<string, Obj>();
  for (const x of [...change.patches, ...extra]) merged.set(refOf(x), mergePatch(merged.get(refOf(x)) ?? {}, x, true));
  return { proposal: { ...change, title: `${change.title.replace(/ \(repaired\)$/, "")} (repaired)`, patches: [...merged.values()] }, note: notes.join(" ") };
}

// --- the choice ----------------------------------------------------------

export interface Best { chosen: string[]; evaluation: Evaluation; days: number; left: { id: string; reason: string }[]; role: { id: string; reason: string }[]; tried: number }

/**
 * Savings do not add up, so no ranking of single changes can find the best set. Every combination that fits the
 * days is priced, and the failure drills then run from the largest saving down until one combination passes.
 */
export function* searchBest(p: Prepared, proposals: Proposal[], days: number): Generator<{ done: number; total: number }, Best> {
  const usable: Proposal[] = [];
  const broken = new Map<string, string>();
  for (const x of proposals) {
    try {
      apply(p, [x]);
      usable.push(x);
    } catch (e) {
      broken.set(x.id, messageOf(e));
    }
  }
  const sets = Array.from({ length: 1 << usable.length }, (_, mask) => usable.filter((_, k) => mask & (1 << k)))
    .map((set) => ({ set, days: set.reduce((n, x) => n + x.days, 0) })).filter((c) => c.set.length && c.days <= days);
  const priced = [];
  for (const c of sets) {
    priced.push({ ...c, applied: apply(p, c.set) });
    yield { done: priced.length, total: sets.length };
  }
  priced.sort((a, b) => Math.round(a.applied.bill - b.applied.bill) || a.days - b.days || a.set.length - b.set.length);
  let best = { set: [] as Proposal[], days: 0, evaluation: evaluate(p, []) };
  for (const c of priced) {
    yield { done: sets.length, total: sets.length };
    const evaluation = evaluate(p, c.set, c.applied);
    if (evaluation.saving <= 0.5) break;
    if (evaluation.verdict !== "ship") continue;
    best = { set: c.set, days: c.days, evaluation };
    break;
  }
  const left = proposals.filter((x) => !best.set.includes(x)).map((x) => {
    if (broken.has(x.id)) return { id: x.id, reason: broken.get(x.id)! };
    const e = evaluate(p, proposals.filter((y) => y === x || best.set.includes(y)));
    const stop = e.findings.find((f) => f.level === "hold");
    if (stop) return { id: x.id, reason: stop.text };
    const more = e.saving - best.evaluation.saving;
    if (more <= 0.5) return { id: x.id, reason: more < -0.5 ? `It would raise the bill by ${usd(-more)} a month on top of this set.` : "It passes, but takes nothing more off the bill on top of this set." };
    return { id: x.id, reason: `It would save ${usd(more)} more, but needs ${dayText(x.days)} and ${dayText(days - best.days)} ${days - best.days === 1 ? "is" : "are"} left.` };
  });
  const role = best.set.length < 2 ? [] : best.set.map((x) => {
    const e = evaluate(p, best.set.filter((y) => y !== x));
    const total = usd(best.evaluation.saving);
    return { id: x.id, reason: e.verdict === "hold" ? "Without it the rest of the set is not safe." : e.saving > 0.5 ? `Without it the bill drops ${usd(e.saving)} instead of ${total}.` : "Without it the bill does not drop." };
  });
  return { chosen: best.set.map((x) => x.id), evaluation: best.evaluation, days: best.days, left, role, tried: priced.length };
}

export function bestSet(p: Prepared, proposals: Proposal[], days: number): Best {
  const search = searchBest(p, proposals, days);
  for (let step = search.next(); ; step = search.next()) if (step.done) return step.value;
}

/** First drafts for a cluster nobody has reviewed: CPU requests well above the busy hour. */
export function proposeFromUsage(p: Prepared): Proposal[] {
  const perCore = p.today.nodes.reduce((n, x) => n + x.price, 0) / p.today.nodes.reduce((n, x) => n + x.cpu, 0);
  return p.today.workloads.flatMap((w) => {
    if (!w.usage || !w.replicas) return [];
    const need = w.hpa ? (w.hpa.target < HPA_TARGET ? (w.cpu * w.hpa.target) / HPA_TARGET : w.cpu) : (w.usage.busyCpu / w.replicas) * CPU_SPARE;
    if (need > w.cpu * 0.8) return [];
    const patches: Obj[] = [sizePatch(w, { cpu: need })];
    if (w.hpa) patches.push(autoscalerPatch(w));
    return [{ id: w.key.replace("/", "-"), title: `Right-size ${w.key}`, claimed: Math.round((w.cpu - need) * w.replicas * perCore * HOURS), days: 1, patches }];
  }).sort((a, b) => b.claimed - a.claimed).slice(0, 8);
}

import type { Obj } from "./patch";
import { matches, tolerates, wantsNode, ZONE, type Model, type Node, type Workload } from "./model";

export interface Pod { id: string; w: Workload; diskZone?: string }
export interface Slot { node: Node; pods: Pod[]; count: Map<Workload, number>; cpu: number; mem: number }
export interface Blocked { node: string; by: string; budget: string | null; workload: Workload }
export interface State { workloads: Workload[]; slots: Slot[]; removed: Node[]; added: Node[]; blocked: Blocked[]; unplaced: Pod[]; phiPool: boolean }
export interface Loss {
  name: string; kind: "zone" | "spot"; gone: string[]; slots: Slot[]; down: Pod[]; paused: Pod[];
  short: { workload: string; needed: number; up: number }[];
  /** The fewest pods each critical workload keeps, over every order tried. */
  fewest: Map<string, number>;
}

const copy = (slots: Slot[]): Slot[] => slots.map((s) => ({ ...s, pods: [...s.pods], count: new Map(s.count) }));
const put = (s: Slot, p: Pod) => {
  s.pods.push(p); s.count.set(p.w, (s.count.get(p.w) ?? 0) + 1); s.cpu += p.w.cpu; s.mem += p.w.mem;
};
const take = (s: Slot, p: Pod) => {
  s.pods.splice(s.pods.lastIndexOf(p), 1); s.cpu -= p.w.cpu; s.mem -= p.w.mem;
  const left = s.count.get(p.w)! - 1;
  if (left) s.count.set(p.w, left);
  else s.count.delete(p.w);
};
const order = (a: Pod, b: Pod) => b.w.priority - a.w.priority || b.w.cpu - a.w.cpu || a.id.localeCompare(b.id);

function remember<A extends object, B extends object>(f: (a: A, b: B) => boolean) {
  const known = new WeakMap<A, WeakMap<B, boolean>>();
  return (a: A, b: B): boolean => {
    let row = known.get(a);
    if (!row) known.set(a, (row = new WeakMap()));
    let v = row.get(b);
    if (v === undefined) row.set(b, (v = f(a, b)));
    return v;
  };
}
// A search over all combinations asks the same label questions millions of times.
const admits = remember((spec: Obj, n: Node) => tolerates(spec, n) && wantsNode(spec, n));
const selects = remember((selector: Obj, w: Workload) => matches(selector, w.labels));
const wants = remember(wantsNode);
const picks = (selector: Obj | undefined, w: Workload) => !!selector && selects(selector, w);

const antiTerms = (w: Workload): Obj[] => w.spec.affinity?.podAntiAffinity?.requiredDuringSchedulingIgnoredDuringExecution ?? [];

/** Every hard rule of the scheduler except free room, with the cluster-wide counts taken once per pod. */
function rules(p: Pod, slots: Slot[]): (slot: Slot) => boolean {
  const { spec, namespace } = p.w;
  const tally = (key: string, selector: Obj | undefined, eligible: (s: Slot) => boolean) => {
    const counts = new Map<string, number>();
    for (const s of slots) {
      const domain = s.node.labels[key];
      if (domain === undefined || !eligible(s)) continue;
      let n = counts.get(domain) ?? 0;
      for (const [w, k] of s.count) if (w.namespace === namespace && picks(selector, w)) n += k;
      counts.set(domain, n);
    }
    return counts;
  };
  const spreads = (spec.topologySpreadConstraints ?? []).filter((c: Obj) => c.whenUnsatisfiable !== "ScheduleAnyway").map((c: Obj) => {
    const counts = tally(c.topologyKey, c.labelSelector, (s) => wants(spec, s.node));
    const least = counts.size < (c.minDomains ?? 1) ? 0 : Math.min(...counts.values());
    return { key: c.topologyKey, counts, room: c.maxSkew + least - (picks(c.labelSelector, p.w) ? 1 : 0) };
  });
  const avoid = antiTerms(p.w).map((t) => ({ key: t.topologyKey, counts: tally(t.topologyKey, t.labelSelector, () => true) }));
  // Anti-affinity also holds the other way round: a running pod can refuse the new one.
  const refused: { key: string; domain: string }[] = [];
  for (const s of slots) for (const w of s.count.keys()) {
    if (!w.spec.affinity || w.namespace !== namespace) continue;
    for (const t of antiTerms(w)) if (picks(t.labelSelector, p.w)) refused.push({ key: t.topologyKey, domain: s.node.labels[t.topologyKey] });
  }
  return ({ node }) =>
    admits(spec, node) && (!p.diskZone || p.diskZone === node.zone) &&
    spreads.every((c: { key: string; counts: Map<string, number>; room: number }) => (c.counts.get(node.labels[c.key]) ?? Infinity) <= c.room) &&
    avoid.every((c) => !c.counts.get(node.labels[c.key])) &&
    !refused.some((r) => node.labels[r.key] === r.domain);
}

const hasRoom = (p: Pod, s: Slot, cpu = s.cpu, mem = s.mem, pods = s.pods.length) =>
  cpu + p.w.cpu <= s.node.cpu + 1e-6 && mem + p.w.mem <= s.node.mem + 1e-6 && pods < s.node.pods;

/** Like the default scheduler: spread a workload over zones, then nodes, then take the emptiest node. */
function place(p: Pod, slots: Slot[]): Slot | null {
  const open = slots.filter((s) => hasRoom(p, s) && admits(p.w.spec, s.node));
  if (!open.length) return null;
  const allowed = rules(p, slots);
  const inZone = new Map<string, number>();
  for (const s of slots) inZone.set(s.node.zone, (inZone.get(s.node.zone) ?? 0) + (s.count.get(p.w) ?? 0));
  let best: Slot | null = null;
  let bestScore = Infinity;
  for (const s of open) {
    const score = inZone.get(s.node.zone)! * 1e6 + (s.count.get(p.w) ?? 0) * 1e3 + (s.cpu / s.node.cpu + s.mem / s.node.mem) * 100;
    if (score < bestScore && allowed(s)) [best, bestScore] = [s, score];
  }
  if (best) put(best, p);
  return best;
}

/** Preemption: evict the fewest, least important pods that make room. Returns the evicted pods. */
function preempt(p: Pod, slots: Slot[]): Pod[] | null {
  let best: { slot: Slot; out: Pod[] } | null = null;
  const allowed = rules(p, slots);
  for (const s of slots) {
    if (!allowed(s)) continue;
    let [cpu, mem, n] = [s.cpu, s.mem, s.pods.length];
    const out: Pod[] = [];
    for (const q of s.pods.filter((x) => x.w.priority < p.w.priority).sort((a, b) => a.w.priority - b.w.priority || b.w.cpu - a.w.cpu)) {
      if (hasRoom(p, s, cpu, mem, n)) break;
      out.push(q); cpu -= q.w.cpu; mem -= q.w.mem; n -= 1;
    }
    if (hasRoom(p, s, cpu, mem, n) && (!best || out.length < best.out.length)) best = { slot: s, out };
  }
  if (!best) return null;
  for (const q of best.out) take(best.slot, q);
  put(best.slot, p);
  return best.out;
}

function podsOf(m: Model): Pod[] {
  return m.workloads.flatMap((w) => {
    const zones = w.hasDisk ? [...new Set(m.nodes.filter((n) => admits(w.spec, n)).map((n) => n.zone))].sort() : [];
    return Array.from({ length: w.replicas }, (_, i): Pod => ({ id: `${w.key}-${i}`, w, diskZone: zones[i % zones.length] }));
  }).sort(order);
}

function emptySlot(m: Model, node: Node): Slot {
  const on = m.daemons.filter((d) => admits(d.spec, node));
  return { node, pods: [], count: new Map(), cpu: on.reduce((n, d) => n + d.cpu, 0), mem: on.reduce((n, d) => n + d.mem, 0) };
}

const MAX_NEW = 40;

/** The settled cluster: schedule every pod, start nodes for the ones that do not fit, then remove every node that can be drained. */
export function settle(m: Model): State {
  const slots = m.nodes.map((n) => emptySlot(m, n));
  const st: State = { workloads: m.workloads, slots, removed: [], added: [], blocked: [], unplaced: [], phiPool: m.nodes.some((n) => n.phi) };
  const shapes = [...new Map(m.nodes.map((n) => [n.shape + n.zone, n])).values()].sort((a, b) => a.price - b.price);
  for (const p of podsOf(m)) {
    if (place(p, slots)) continue;
    const grown = st.added.length < MAX_NEW && shapes.some((like) => {
      const name = `new-${st.added.length + 1}`;
      const node = { ...like, name, labels: { ...like.labels, "kubernetes.io/hostname": name } };
      const fresh = emptySlot(m, node);
      slots.push(fresh);
      if (hasRoom(p, fresh) && rules(p, slots)(fresh)) {
        put(fresh, p);
        st.added.push(node);
        return true;
      }
      slots.pop();
      return false;
    });
    if (!grown) st.unplaced.push(p);
  }
  consolidate(st);
  return st;
}

function consolidate(st: State): void {
  for (let again = true; again;) {
    again = false;
    st.blocked = [];
    const load = (s: Slot) => s.pods.reduce((n, p) => n + p.w.cpu, 0);
    for (const s of [...st.slots].sort((a, b) => load(a) - load(b) || a.node.name.localeCompare(b.node.name))) {
      const rest = st.slots.filter((x) => x !== s);
      const free = rest.reduce((n, x) => n + x.node.cpu - x.cpu, 0);
      if (load(s) > free + 1e-6) continue;
      const pods = [...s.pods].sort(order);
      const moved: { to: Slot; p: Pod }[] = [];
      const undo = () => { for (const m of moved.reverse()) take(m.to, m.p); };
      for (const p of pods) {
        const to = place(p, rest);
        if (!to) break;
        moved.push({ to, p });
      }
      if (moved.length < pods.length) { undo(); continue; }
      // A drain evicts one pod at a time and waits for its replacement, so one allowed eviction is enough.
      const stop = s.pods.find((p) => p.w.pinned || (p.w.budget && p.w.budget.healthy >= p.w.replicas));
      if (stop) {
        undo();
        st.blocked.push({ node: s.node.name, by: stop.w.pinned ? "its do-not-disrupt annotation" : `disruption budget ${stop.w.budget!.namespace}/${stop.w.budget!.name}`, budget: stop.w.pinned ? null : stop.w.budget!.name, workload: stop.w });
        continue;
      }
      const isNew = st.added.indexOf(s.node);
      if (isNew >= 0) st.added.splice(isNew, 1);
      else st.removed.push(s.node);
      st.slots = rest;
      again = true;
      break;
    }
  }
}

type Survivors = Pick<Loss, "slots" | "down" | "paused">;
const running = (slots: Slot[], w: Workload) => slots.reduce((n, s) => n + (s.count.get(w) ?? 0), 0);

function reschedule(st: State, gone: (n: Node) => boolean, last: Workload | null): Survivors {
  const slots = copy(st.slots.filter((s) => !gone(s.node)));
  const turn = (a: Pod, b: Pod) => b.w.priority - a.w.priority || Number(a.w === last) - Number(b.w === last) || order(a, b);
  const queue = st.slots.filter((s) => gone(s.node)).flatMap((s) => s.pods).sort(turn);
  const waiting: Pod[] = [];
  while (queue.length) {
    const p = queue.shift()!;
    if (place(p, slots)) continue;
    const out = preempt(p, slots);
    if (!out) waiting.push(p);
    else queue.push(...out), queue.sort(turn);
  }
  return { slots, down: waiting.filter((p) => p.w.critical), paused: waiting.filter((p) => !p.w.critical) };
}

/**
 * Take nodes away at once, with no new capacity, and see what the survivors can carry.
 * The scheduler serves pods of equal priority in arrival order, which nobody controls. So when some critical
 * pod finds no room, each critical workload is also tried in last place, and its worst result counts.
 */
function lose(st: State, name: string, kind: Loss["kind"], gone: (n: Node) => boolean): Loss {
  const critical = st.workloads.filter((w) => w.critical);
  const first = reschedule(st, gone, null);
  const tries = [first, ...(first.down.length ? critical.map((w) => reschedule(st, gone, w)) : [])];
  const gap = (t: Survivors, w: Workload) => w.needed - running(t.slots, w);
  const worst = (t: Survivors) => Math.max(0, ...critical.map((w) => gap(t, w)));
  const shown = tries.reduce((a, b) => (worst(b) > worst(a) ? b : a));
  const fewest = new Map(critical.map((w) => [w.key, Math.min(...tries.map((t) => running(t.slots, w)))]));
  const short = critical.map((w) => ({ workload: w.key, needed: w.needed, up: fewest.get(w.key)! })).filter((x) => x.up < x.needed);
  return { name, kind, gone: st.slots.filter((s) => gone(s.node)).map((s) => s.node.name), short, fewest, ...shown };
}

export function losses(st: State): Loss[] {
  const zones = [...new Set(st.slots.map((s) => s.node.labels[ZONE]))].sort();
  const out = zones.map((z) => lose(st, z, "zone", (n) => n.zone === z));
  if (st.slots.some((s) => s.node.spot)) out.push(lose(st, "Spot", "spot", (n) => n.spot));
  return out;
}

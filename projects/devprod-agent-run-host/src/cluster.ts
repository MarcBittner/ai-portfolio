export type Agent = {
  id: string;
  tenant: string;
  name: string;
  state: "running" | "hibernated" | "pending";
  node: string | null;
  restarts: number;
  version: string;
};
export type Node = { id: string; slots: number; healthy: boolean };

export const NODE_USD_PER_HOUR = 0.17;

export function place(nodes: Node[], agents: Agent[]): string | null {
  const free = nodes
    .filter((n) => n.healthy)
    .map((n) => ({ id: n.id, free: n.slots - agents.filter((a) => a.node === n.id).length }))
    .filter((n) => n.free > 0)
    .sort((a, b) => a.free - b.free || a.id.localeCompare(b.id));
  return free[0]?.id ?? null;
}

/** Moves agents off dead nodes, adds a node when nothing fits and removes empty ones. Returns what changed. */
export function reconcile(nodes: Node[], agents: Agent[], maxNodes = 5): string[] {
  const changes: string[] = [];
  const healthy = new Set(nodes.filter((n) => n.healthy).map((n) => n.id));
  for (const a of agents) {
    if (a.node && !healthy.has(a.node)) {
      changes.push(`${a.id} lost with ${a.node}`);
      a.node = null;
      a.state = "pending";
      a.restarts += 1;
    }
  }
  for (const a of agents.filter((x) => x.state === "pending")) {
    let target = place(nodes, agents);
    if (!target && nodes.filter((n) => n.healthy).length < maxNodes) {
      const id = `node-${Math.max(0, ...nodes.map((n) => Number(n.id.split("-")[1]))) + 1}`;
      nodes.push({ id, slots: 3, healthy: true });
      changes.push(`autoscaler added ${id}`);
      target = id;
    }
    if (!target) continue;
    a.node = target;
    a.state = "running";
    changes.push(`${a.id} scheduled on ${target}`);
  }
  for (let i = nodes.length - 1; i >= 0; i--) {
    const n = nodes[i];
    const empty = !agents.some((a) => a.node === n.id);
    if (n.healthy && empty && nodes.filter((x) => x.healthy).length > 1) {
      nodes.splice(i, 1);
      changes.push(`autoscaler removed empty ${n.id}`);
    }
  }
  return changes;
}

export type Probe = { errors: number; total: number; p95Ms: number };

export function judgeCanary(baseline: Probe, canary: Probe): { promote: boolean; reason: string } {
  const be = baseline.errors / baseline.total;
  const ce = canary.errors / canary.total;
  if (ce > be + 0.02)
    return { promote: false, reason: `error rate ${(ce * 100).toFixed(0)}% against baseline ${(be * 100).toFixed(0)}%` };
  if (canary.p95Ms > baseline.p95Ms * 1.25)
    return { promote: false, reason: `p95 ${canary.p95Ms} ms against baseline ${baseline.p95Ms} ms` };
  return { promote: true, reason: "error rate and p95 within bounds" };
}

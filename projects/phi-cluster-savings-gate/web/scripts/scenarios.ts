import { readFileSync } from "node:fs";
import { parseProposals } from "../src/engine/input";
import type { Node } from "../src/engine/model";
import { evaluate, fixFor, prepare } from "../src/engine/plan";
import type { Pod, Slot } from "../src/engine/schedule";

// Prints what the engine predicts for the sample, in a form tests/real_scheduler.py can replay.
const file = (n: string) => readFileSync(`src/sample/${n}`, "utf8");
const p = prepare({
  cluster: file("cluster.yaml"), usage: file("usage.csv"), prices: file("prices.csv"), proposals: "",
  commitment: 28, discount: 0.27, days: 6, criticalLabel: "tier=critical", phiLabel: "data-class=phi",
});
const all = parseProposals(file("changes.yaml"));
const by = (...ids: string[]) => all.filter((x) => ids.includes(x.id));
const fixed = fixFor(p, by("eligibility-cpu")[0])!.proposal;
const sets = {
  today: [],
  "four cuts that pass alone": by("claims-batch-cpu", "risk-scoring-cpu", "report-builder-spot", "converter-budget"),
  "best safe set": by("claims-batch-cpu", "report-builder-spot", "converter-budget"),
  "all five with the repaired autoscaler": [fixed, ...by("claims-batch-cpu", "risk-scoring-cpu", "report-builder-spot", "converter-budget")],
};

const agent = { cpu: 770, mem: 2048 };
const node = (n: Node) => ({ name: n.name, labels: n.labels, taints: n.taints, cpu: n.cpu - agent.cpu, mem: n.mem - agent.mem, pods: n.pods });
const pod = (x: Pod, on: string | null) => ({
  name: x.id.replace("/", "-"), namespace: x.w.namespace, workload: x.w.key, labels: x.w.labels, priority: x.w.spec.priorityClassName ?? null,
  cpu: x.w.cpu, mem: x.w.mem, zone: x.diskZone ?? null, node: on,
  nodeSelector: x.w.spec.nodeSelector ?? {}, tolerations: x.w.spec.tolerations ?? [], spread: x.w.spec.topologySpreadConstraints ?? [],
});
const running = (slots: Slot[]) => slots.flatMap((s) => s.pods.map((x) => pod(x, s.node.name)));
const out = [];
for (const [name, set] of Object.entries(sets)) {
  const e = evaluate(p, set);
  const st = e.after;
  const critical = st.workloads.filter((w) => w.critical);
  out.push({
    name: `${name}: scheduled from empty`, nodes: st.slots.map((s) => node(s.node)), short: {},
    pods: running(st.slots).map((x) => ({ ...x, node: null })), fewest: Object.fromEntries(critical.map((w) => [w.key, w.replicas])),
  });
  for (const l of e.losses) {
    const left = st.slots.filter((s) => !l.gone.includes(s.node.name));
    const lost = running(st.slots.filter((s) => l.gone.includes(s.node.name))).map((x) => ({ ...x, node: null }));
    const replay = (title: string, last: string | null, short: object) => out.push({
      name: `${name}: ${l.name} lost${title}`, nodes: left.map((s) => node(s.node)), fewest: Object.fromEntries(l.fewest), short,
      pods: [...running(left), ...lost.sort((a, b) => Number(a.workload === last) - Number(b.workload === last) || b.cpu - a.cpu)],
    });
    replay("", null, {});
    for (const s of l.short) replay(`, ${s.workload} last`, s.workload, { [s.workload]: s.needed });
  }
}
console.log(JSON.stringify(out));

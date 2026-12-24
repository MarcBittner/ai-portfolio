import { describe, expect, it } from "vitest";
import { bestSet, evaluate, fixFor, prepare, proposeFromUsage, type Inputs } from "./plan";
import { parseProposals } from "./input";
import { cpu, mem, messageOf } from "./quantity";
import { mergePatch } from "./patch";
import { hourlyBill } from "./cost";

// Every expected number below was worked out by hand; the arithmetic is in the test.

const node = (name: string, zone: string, cores = 4, extra = "", taints = "") => `
kind: Node
metadata:
  name: ${name}
  labels: {topology.kubernetes.io/zone: ${zone}, node.kubernetes.io/instance-type: box, pool: main${extra}}
spec: {${taints}}
status: {allocatable: {cpu: "${cores}", memory: 64Gi, pods: "50"}}`;

const workload = (name: string, replicas: number, cores: number, o: { labels?: string; spec?: string; kind?: string; top?: string; ann?: string } = {}) => `
kind: ${o.kind ?? "Deployment"}
metadata: {name: ${name}, namespace: app}
spec:
  replicas: ${replicas}
  selector: {matchLabels: {app: ${name}}}
  ${o.top ?? ""}
  template:
    metadata: {labels: {app: ${name}${o.labels ?? ""}}, annotations: {${o.ann ?? ""}}}
    spec:
      ${o.spec ?? ""}
      containers:
        - name: main
          resources: {requests: {cpu: "${cores}", memory: 1Gi}, limits: {memory: 1Gi}}`;

const pdb = (name: string, rule: string) => `
kind: PodDisruptionBudget
metadata: {name: ${name}, namespace: app}
spec: {${rule}, selector: {matchLabels: {app: ${name}}}}`;

const priority = `
kind: PriorityClass
metadata: {name: high}
value: 1000`;

const CRITICAL = { labels: ", tier: critical", spec: "priorityClassName: high" };
const six = ["a", "b", "c"].flatMap((z) => [1, 2].map((i) => node(`${z}${i}`, z)));

const inputs = (docs: string[], usage: string[] = [], o: Partial<Inputs> = {}): Inputs => ({
  cluster: docs.join("\n---"),
  usage: ["namespace,workload,busy_cpu,peak_memory", ...usage].join("\n"),
  prices: "instance_type,on_demand,spot\nbox,1,0.3",
  proposals: "",
  commitment: 0,
  discount: 0.27,
  days: 5,
  criticalLabel: "tier=critical",
  phiLabel: "data-class=phi",
  ...o,
});

const change = (id: string, patches: object[], o: { days?: number; claimed?: number } = {}) => ({
  id, title: id, claimed: o.claimed ?? 1000, days: o.days ?? 1, patches: patches as never[],
});
const scale = (name: string, replicas: number) => ({ kind: "Deployment", metadata: { name, namespace: "app" }, spec: { replicas } });
const request = (name: string, r: object, limits?: object) => ({
  kind: "Deployment", metadata: { name, namespace: "app" },
  spec: { template: { spec: { containers: [{ name: "main", resources: { requests: r, ...(limits ? { limits } : {}) } }] } } },
});
const run = (i: Inputs, ...p: ReturnType<typeof change>[]) => evaluate(prepare(i), p);
const codes = (e: ReturnType<typeof run>) => e.findings.filter((f) => f.level === "hold").map((f) => f.code);

describe("reading Kubernetes files", () => {
  it("reads quantities", () => {
    expect([cpu("250m"), cpu("2"), cpu(1.5)]).toEqual([250, 2000, 1500]);
    expect([mem("1Gi"), mem("512Mi"), mem("1000M"), mem(1048576)]).toEqual([1024, 512, 953.67431640625, 1]);
    expect(() => cpu("lots")).toThrow(/lots/);
  });

  it("merges patches the way Kubernetes does: containers by name, null deletes, tolerations replaced", () => {
    const base = { spec: { minAvailable: 6, containers: [{ name: "a", image: "x", cpu: 1 }, { name: "b", cpu: 2 }], tolerations: [{ key: "old" }] } };
    expect(mergePatch(base, { spec: { minAvailable: null, maxUnavailable: 1, containers: [{ name: "a", cpu: 9 }], tolerations: [{ key: "new" }] } }))
      .toEqual({ spec: { maxUnavailable: 1, containers: [{ name: "a", image: "x", cpu: 9 }, { name: "b", cpu: 2 }], tolerations: [{ key: "new" }] } });
    expect(base.spec.minAvailable).toBe(6);
  });

  it("names what is wrong with a bad file instead of guessing", () => {
    expect(() => prepare(inputs(["kind: [oops"]))).toThrow(/cluster file/i);
    expect(() => prepare(inputs([workload("a", 1, 1)]))).toThrow(/no Node/i);
    expect(() => prepare(inputs([node("a", "a")]))).toThrow(/no Deployment/i);
    expect(() => prepare(inputs([node("a", "a"), workload("a", 1, 1)], [], { prices: "instance_type,on_demand,spot\nother,1,1" }))).toThrow(/box/);
    expect(() => prepare(inputs([node("a", "a"), workload("a", 1, 1)], ["app,a,abc,1Gi"]))).toThrow(/line 2/);
    expect(() => prepare(inputs([node("a", "a"), workload("a", 1, 1)], [], { commitment: NaN }))).toThrow(/commitment/i);
    expect(() => parseProposals("- id: x\n  title: y")).toThrow(/patches/);
  });

  it("names the object with a broken shape and shows no raw error", () => {
    const say = (docs: string[]) => { try { prepare(inputs(docs)); } catch (e) { return messageOf(e); } return ""; };
    expect(say([node("a", "a"), workload("a", 1, 1), "\nkind: DaemonSet\nmetadata: {name: agent, namespace: app}\nspec: null"])).toMatch(/DaemonSet app\/agent/);
    expect(say([node("a", "a").replace("spec: {}", "spec: {taints: x}"), workload("a", 1, 1)])).toMatch(/Node a/);
    const deep = say([`a: ${"[".repeat(3000)}`]);
    expect(deep).toMatch(/nested too deeply/);
    for (const m of [deep, messageOf(new TypeError("Cannot read properties of null (reading 'x')"))]) expect(m).not.toMatch(/undefined|call stack|Cannot read/);
  });

  it("reads a kubectl List and reports a patch that has no target", () => {
    const list = `kind: List\nitems:\n  - {kind: Node, metadata: {name: n, labels: {topology.kubernetes.io/zone: a, node.kubernetes.io/instance-type: box}}, status: {allocatable: {cpu: "4", memory: 8Gi}}}
  - {kind: Deployment, metadata: {name: a, namespace: app}, spec: {replicas: 1, template: {spec: {containers: [{name: main}]}}}}`;
    const p = prepare(inputs([list]));
    expect(p.today.nodes.length).toBe(1);
    expect(() => evaluate(p, [change("x", [scale("ghost", 1)])])).toThrow(/Deployment app\/ghost/);
  });
});

describe("the bill", () => {
  it("charges the commitment first, so cuts below it save nothing", () => {
    // 5.84 an hour at 27% off covers 5.84 / 0.73 = 8 of list price.
    expect(hourlyBill(10, 0, 5.84, 0.27)).toBeCloseTo(7.84);
    expect(hourlyBill(7, 0, 5.84, 0.27)).toBeCloseTo(5.84);
    expect(hourlyBill(7, 0.6, 5.84, 0.27)).toBeCloseTo(6.44);
  });

  it("drops only when a whole node can leave", () => {
    // 3 nodes of 4 cores, 9 pods. At 0.9 cores a node holds 4, two hold 8 < 9. At 0.8 a node holds 5, two hold 10.
    const i = inputs([node("a", "a"), node("b", "b"), node("c", "c"), workload("w", 9, 1)]);
    const small = run(i, change("s", [request("w", { cpu: "900m" })]));
    expect(small.saving).toBe(0);
    expect(small.why).toMatch(/0\.9 cores/);
    const big = run(i, change("b", [request("w", { cpu: "800m" })]));
    expect(big.removed.length).toBe(1);
    expect(big.saving).toBeCloseTo(730);
  });

  it("shows how much of a removed node was already committed", () => {
    // List 3.00 an hour, 1.825 committed covers 2.50. One node leaving saves 0.50, not 1.00.
    const i = inputs([node("a", "a"), node("b", "b"), node("c", "c"), workload("w", 9, 1)], [], { commitment: 1.825 });
    expect(run(i, change("b", [request("w", { cpu: "800m" })])).saving).toBeCloseTo(365);
  });
});

describe("autoscaling", () => {
  const hpa = `
kind: HorizontalPodAutoscaler
metadata: {name: api, namespace: app}
spec:
  scaleTargetRef: {kind: Deployment, name: api}
  minReplicas: 2
  maxReplicas: 40
  metrics: [{type: Resource, resource: {name: cpu, target: {type: Utilization, averageUtilization: 60}}}]`;
  const i = inputs([...six, workload("api", 10, 1), hpa], ["app,api,6,500Mi"]);

  it("doubles the pods when the CPU request is halved, so nothing is saved", () => {
    // Busy 6 cores. 6 / (1 x 0.6) = 10 pods; 6 / (0.5 x 0.6) = 20 pods. 10 cores either way.
    const e = run(i, change("half", [request("api", { cpu: "500m" })]));
    const [b, a] = [e.before, e.after].map((s) => s.workloads.find((w) => w.name === "api")!.replicas);
    expect([b, a]).toEqual([10, 20]);
    expect(e.saving).toBe(0);
    expect(e.why).toMatch(/10 to 20 pods/);
  });

  it("offers a fix that raises the target to 80% and cuts only what that allows", () => {
    // 60% of 1 core is 600m in use; 80% of 750m is the same 600m, so 10 pods stay 10.
    const p = prepare(i);
    const bad = change("half", [request("api", { cpu: "500m" })]);
    const fixed = fixFor(p, bad)!;
    expect(fixed.note).toMatch(/80%/);
    const w = evaluate(p, [fixed.proposal]).after.workloads.find((x) => x.name === "api")!;
    expect([w.replicas, w.cpu]).toEqual([10, 750]);
  });

  it("holds a cut that would need more pods than the autoscaler may start", () => {
    // 6 / (0.2 x 0.6) = 50 pods, the limit is 40.
    expect(codes(run(i, change("tiny", [request("api", { cpu: "200m" })])))).toContain("hpa-max");
  });
});

describe("draining a node", () => {
  it("cannot remove a node when the disruption budget allows no eviction", () => {
    // 3 pods one per zone; budget wants all 3. 9 filler pods of 1 core drop to 3: 6 cores fit on 2 nodes, but no node drains.
    const docs = [node("a", "a"), node("b", "b"), node("c", "c"), workload("old", 3, 1), pdb("old", "minAvailable: 3"), workload("fill", 9, 1)];
    const cut = change("cut", [scale("fill", 3)]);
    const stuck = run(inputs(docs), cut);
    expect(stuck.saving).toBe(0);
    expect(stuck.why).toMatch(/app\/old/);
    // With the budget repaired 6 pods of 1 core still need 2 nodes: 1 leaves.
    const repair = change("repair", [{ kind: "PodDisruptionBudget", metadata: { name: "old", namespace: "app" }, spec: { minAvailable: null, maxUnavailable: 1 } }]);
    expect(run(inputs(docs), repair).saving).toBe(0);
    expect(run(inputs(docs), cut, repair).saving).toBeCloseTo(730);
    const fix = fixFor(prepare(inputs(docs)), cut)!;
    expect(evaluate(prepare(inputs(docs)), [fix.proposal]).saving).toBeCloseTo(730);
  });

  it("keeps a pod with a disk in the zone of its disk", () => {
    // db has a pod per zone and one node per zone, so no node can leave even though 2 cores fit anywhere.
    const db = workload("db", 3, 1, { kind: "StatefulSet", top: "volumeClaimTemplates: [{metadata: {name: data}}]" });
    const e = run(inputs([node("a", "a"), node("b", "b"), node("c", "c"), db, workload("fill", 9, 1)]), change("cut", [scale("fill", 1)]));
    expect(e.removed).toEqual([]);
  });
});

describe("losing a zone", () => {
  // 6 nodes of 4 cores, two per zone. 5 critical pods of 2 cores = 10, two fillers of 7 = 14. 24 of 24 cores.
  const docs = [...six, priority, workload("care", 5, 2, CRITICAL), workload("f", 7, 1), workload("g", 7, 1)];
  const f = change("f", [scale("f", 2)]);
  const g = change("g", [scale("g", 2)]);

  it("passes each cut alone and stops the two together", () => {
    // One cut: 10 + 7 + 2 = 19 cores, 5 nodes. Worst zone loss leaves 3 nodes = 6 places for 5 critical pods.
    for (const one of [f, g]) {
      const e = run(inputs(docs), one);
      expect([e.saving, codes(e)]).toEqual([730, []]);
    }
    // Both: 10 + 2 + 2 = 14 cores, 4 nodes as 2/1/1. Losing the pair leaves 2 nodes = 4 places for 5 pods.
    const both = run(inputs(docs), f, g);
    expect(codes(both)).toEqual(["zone-loss"]);
    expect(both.findings[0].text).toMatch(/care/);
    expect(both.losses.find((l) => l.short.length)!.short).toEqual([{ workload: "app/care", needed: 5, up: 4 }]);
  });

  it("accepts the lower number when the disruption budget says fewer pods are enough", () => {
    expect(codes(run(inputs([...docs, pdb("care", "minAvailable: 4")]), f, g))).toEqual([]);
  });

  it("assumes the unlucky order when critical pods of equal priority compete", () => {
    // 6 nodes of 4 cores hold two critical workloads of 5 pods x 2 = 20 cores. A zone loss leaves 4 nodes = 8 places for 10 pods.
    // The scheduler serves equal priorities in arrival order, so either workload can be the one that is 2 short.
    const p = prepare(inputs([...six, priority, workload("one", 5, 2, CRITICAL), workload("two", 5, 2, CRITICAL)]));
    const zone = p.todayLosses.find((l) => l.name === "a")!;
    expect(zone.short.map((s) => s.workload)).toEqual(["app/one", "app/two"]);
    expect(zone.short.every((s) => s.up < 5)).toBe(true);
  });

  it("does not blame a change for a problem that exists today", () => {
    const full = [...six, priority, workload("care", 12, 2, CRITICAL)];
    const p = prepare(inputs(full));
    expect(p.todayFindings.map((x) => x.code)).toContain("zone-loss");
    expect(codes(evaluate(p, [change("same", [scale("care", 12)])]))).toEqual([]);
  });

  it("finds the best safe set, within the days the team has", () => {
    const p = prepare(inputs(docs));
    const best = bestSet(p, [f, g], 5);
    expect(best.chosen.length).toBe(1);
    expect(best.evaluation.saving).toBeCloseTo(730);
    expect(best.left[0].reason).toMatch(/care/);
    expect(bestSet(p, [{ ...f, days: 3 }, { ...g, days: 2 }], 2).chosen).toEqual(["g"]);
    expect(bestSet(p, [f, g], 0).chosen).toEqual([]);
  });

  it("holds critical pods that would all go when Spot is reclaimed", () => {
    const spot = node("s1", "a", 16, ", karpenter.sh/capacity-type: spot");
    const move = change("spot", [{ kind: "Deployment", metadata: { name: "care", namespace: "app" }, spec: { template: { spec: { nodeSelector: { "karpenter.sh/capacity-type": "spot" } } } } }]);
    expect(codes(run(inputs([...docs, spot]), move))).toContain("spot-loss");
  });
});

describe("PHI and memory rules", () => {
  const PHI = { labels: ", data-class: phi, sidecar.istio.io/inject: \"true\"", spec: "nodeSelector: {data-class: phi}\n      tolerations: [{key: phi, operator: Exists}]" };
  const docs = [node("p", "a", 8, ", data-class: phi", "taints: [{key: phi, effect: NoSchedule}]"), node("m", "a", 8), workload("notes", 2, 1, PHI), workload("web", 2, 1)];

  it("holds a patch that takes the mesh sidecar off a PHI workload, and fixes it with a smaller sidecar", () => {
    const off = change("mesh", [{ kind: "Deployment", metadata: { name: "notes", namespace: "app" }, spec: { template: { metadata: { labels: { "sidecar.istio.io/inject": "false" } } } } }]);
    const p = prepare(inputs(docs));
    // 1 core + the default proxy request of 100m.
    expect(p.today.workloads.find((w) => w.name === "notes")!.cpu).toBe(1100);
    expect(codes(evaluate(p, [off]))).toEqual(["phi-in-transit"]);
    expect(codes(evaluate(p, [fixFor(p, off)!.proposal]))).toEqual([]);
  });

  it("says a PHI workload is outside the mesh today without blaming a change", () => {
    const bare = workload("notes", 2, 1, { ...PHI, labels: ", data-class: phi" });
    const [f] = prepare(inputs([docs[0], docs[1], bare, docs[3]])).todayFindings;
    expect([f.code, f.text]).toEqual(["phi-in-transit", expect.stringMatching(/no Istio sidecar/i)]);
    expect(f.text).not.toMatch(/would leave/);
  });

  it("holds other workloads on PHI nodes and PHI on other nodes", () => {
    const pin = (n: string, v: string | null) => ({ kind: "Deployment", metadata: { name: n, namespace: "app" }, spec: { template: { spec: { nodeSelector: { "data-class": v }, tolerations: [{ key: "phi", operator: "Exists" }] } } } });
    expect(codes(run(inputs(docs), change("in", [pin("web", "phi")])))).toEqual(["phi-isolation"]);
    const crowd = [...docs.slice(0, 2), workload("notes", 9, 1, { labels: PHI.labels, spec: "" }), workload("web", 1, 1, { spec: "nodeSelector: {pool: main}" })];
    expect(prepare(inputs(crowd)).todayFindings.map((x) => x.code)).toContain("phi-isolation");
  });

  it("holds a memory limit under the peak that was measured", () => {
    const i = inputs(docs, ["app,web,1,700Mi"]);
    const p = prepare(i);
    const low = change("mem", [request("web", { memory: "600Mi" }, { memory: "600Mi" })]);
    expect(codes(evaluate(p, [low]))).toEqual(["memory"]);
    const fix = evaluate(p, [fixFor(p, low)!.proposal]);
    expect(codes(fix)).toEqual([]);
    // 700 x 1.2 = 840.
    expect(fix.after.workloads.find((w) => w.name === "web")!.memLimit).toBe(840);
  });

  it("holds a CPU request below what each pod uses in the busy hour", () => {
    // 1.6 cores over 2 pods is 0.8 each.
    expect(codes(run(inputs(docs, ["app,web,1.6,700Mi"]), change("c", [request("web", { cpu: "500m" })])))).toEqual(["cpu"]);
  });
});

it("drafts right-sizing patches from the usage file for a cluster it has never seen", () => {
  // web asks for 2 cores a pod and uses 0.5: 0.5 x 1.25 = 0.625, rounded up to 650m. busy asks for 1 and uses 0.9: left alone.
  const p = prepare(inputs([...six, workload("web", 4, 2), workload("busy", 2, 1)], ["app,web,2,500Mi", "app,busy,1.8,900Mi"]));
  const drafts = proposeFromUsage(p);
  expect(drafts.map((d) => d.title)).toEqual(["Right-size app/web"]);
  expect(evaluate(p, drafts).after.workloads.find((w) => w.name === "web")!.cpu).toBe(650);
});

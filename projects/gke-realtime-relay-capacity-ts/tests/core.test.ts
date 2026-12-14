import assert from "node:assert/strict";
import test from "node:test";
import { parseAllDocuments } from "yaml";
import { manifests, nodePool } from "../src/emit.js";
import { buildPlan, POD_STREAMS } from "../src/model.js";
import { SAMPLES } from "../src/samples.js";
import { spike } from "../src/sim.js";

const failed = (k: string) => buildPlan(SAMPLES[k]).gates.filter((g) => !g.ok).map((g) => g.id);

test("launch-day plan passes every gate", () => {
  assert.deepEqual(failed("launch-day"), []);
});

test("cost-cut plan is blocked on zones, region loss, drain and quota", () => {
  const f = failed("cheap-two-zone");
  for (const id of ["zones", "region-loss", "drain", "quota"]) assert.ok(f.includes(id), id);
});

test("tight latency plan is blocked on latency and ramp only", () => {
  assert.deepEqual(failed("tight-latency").sort(), ["latency", "ramp"]);
});

test("region plans leave room for losing the largest neighbour", () => {
  const plan = buildPlan(SAMPLES["launch-day"]);
  for (const r of plan.regions) {
    assert.ok(r.maxPods * POD_STREAMS * 0.85 >= r.lossPeak, r.region);
    assert.ok(r.maxPods >= r.steadyPods);
  }
});

test("emitted manifests parse and carry the drain, spread and autoscaling settings", () => {
  const plan = buildPlan(SAMPLES["launch-day"]);
  const docs = parseAllDocuments(manifests(plan.regions[0], SAMPLES["launch-day"])).map((d) => d.toJS());
  assert.deepEqual(docs.map((d) => d.kind), ["Deployment", "HorizontalPodAutoscaler", "PodDisruptionBudget", "Service"]);
  assert.equal(docs[0].spec.template.spec.terminationGracePeriodSeconds, 600);
  assert.equal(docs[0].spec.strategy.rollingUpdate.maxUnavailable, 0);
  assert.equal(docs[0].spec.template.spec.topologySpreadConstraints[0].topologyKey, "topology.kubernetes.io/zone");
  assert.equal(docs[1].spec.metrics[0].pods.metric.name, "active_streams");
  assert.equal(docs[1].spec.maxReplicas, plan.regions[0].maxPods);
  assert.equal(docs[3].spec.externalTrafficPolicy, "Local");
});

test("node pool command stays inside the planned node count", () => {
  const plan = buildPlan(SAMPLES["launch-day"]);
  assert.match(nodePool(plan.regions[0]), new RegExp(`--total-max-nodes=${plan.regions[0].nodes}`));
});

test("spike simulation saturates when pods start slowly and holds when they start fast", () => {
  const slow = { ...SAMPLES["tight-latency"] };
  const fast = SAMPLES["launch-day"];
  const r = buildPlan(fast).regions[0];
  assert.equal(spike(r, fast, 120).some((t) => t.saturated), false);
  const rs = buildPlan(slow).regions[0];
  assert.equal(spike(rs, slow, 120).some((t) => t.saturated), true);
});

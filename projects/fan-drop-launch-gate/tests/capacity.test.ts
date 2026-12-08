import assert from "node:assert/strict";
import { test } from "node:test";
import { clampPlan, evaluate, NAIVE, SPIKES, tune } from "../src/capacity";
import { gate } from "../src/gate";
import { parsePlan, proposeCapacity, proposeRules } from "../src/propose";
import { RULES_SCENARIOS } from "../src/scenarios";
import { runEval } from "../src/eval";

test("naive plan fails big spikes with readable reasons", () => {
  const v = evaluate(SPIKES[1], NAIVE);
  assert.equal(v.pass, false);
  assert.equal(Math.round(v.presaveRps), 120);
  assert.ok(v.reasons.some((r) => r.includes("origin")));
  assert.ok(v.reasons.some((r) => r.includes("pre-saves fail")));
});

test("tuner picks counter shards for a small spike and a queue for a big one", () => {
  assert.equal(tune(SPIKES[0])!.plan.queue, false);
  assert.equal(tune(SPIKES[1])!.plan.queue, true);
  assert.equal(tune(SPIKES[2])!.verdict.pass, true);
  assert.equal(tune({ ...SPIKES[2], fans: 5_000_000 }), null);
});

test("plan values are clamped and reported", () => {
  const { plan, problems } = clampPlan({ cacheTtlS: 900, shards: 0, queue: "yes" });
  assert.deepEqual(plan, { cacheTtlS: 60, shards: 1, queue: false });
  assert.equal(problems.length, 2);
  assert.equal(clampPlan({ shards: "x" }).problems.length > 0, true);
});

test("a queue with too few shards builds a backlog and fails on delay", () => {
  const v = evaluate(SPIKES[2], { cacheTtlS: 30, shards: 2, queue: true });
  assert.equal(v.pass, false);
  assert.ok(v.delayS > 30);
});

test("gate needs both rules and capacity", () => {
  const sc = RULES_SCENARIOS[1].policy;
  const good = tune(SPIKES[1])!.plan;
  const fixes = ["presaves.owner_create", "presaves.scoped_list"];
  assert.equal(gate(sc, fixes, SPIKES[1], good).go, true);
  assert.equal(gate(sc, [], SPIKES[1], good).go, false);
  assert.equal(gate(sc, fixes, SPIKES[1], NAIVE).go, false);
});

test("without a model the code answers and says so", async () => {
  const r = await proposeRules(RULES_SCENARIOS[0].policy, undefined);
  assert.equal(r.source.by, "code");
  assert.equal(r.pass, true);
  const c = await proposeCapacity(SPIKES[1], undefined);
  assert.equal(c.source.by, "code");
  assert.equal(c.verdict.pass, true);
});

test("model answers are graded; a failing model falls back honestly", async () => {
  const ok = await proposeCapacity(SPIKES[1], async () => ({ text: 'Sure: {"cache_ttl_s":30,"shards":3,"queue":true}', tier: "fallback", label: "small model" }));
  assert.equal(ok.source.by, "model");
  assert.equal(ok.verdict.pass, true);
  const bad = await proposeCapacity(SPIKES[1], async () => ({ text: '{"cache_ttl_s":0,"shards":4,"queue":false}', tier: "fallback", label: "" }));
  assert.equal(bad.source.by, "model");
  assert.equal(bad.verdict.pass, false);
  const down = await proposeCapacity(SPIKES[1], async () => { throw new Error("busy"); });
  assert.equal(down.source.by, "code");
  assert.match(down.source.note ?? "", /busy/);
  const junk = await proposeRules(RULES_SCENARIOS[0].policy, async () => ({ text: "I cannot help", tier: "offline", label: "x" }));
  assert.equal(junk.source.by, "model");
  assert.equal(junk.pass, false);
  assert.throws(() => parsePlan("no json"));
});

test("eval report is all green", () => {
  const r = runEval();
  assert.equal(r.passed, r.total, JSON.stringify(r.rows.filter((x) => !x.ok)));
});

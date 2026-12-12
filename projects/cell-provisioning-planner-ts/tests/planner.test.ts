import assert from "node:assert/strict";
import { test } from "node:test";
import { stringify, parse } from "yaml";
import { check } from "../src/checks.js";
import { SCENARIOS, type Scenario } from "../src/data.js";
import { ApprovalRequired, Blocked, apply, review, unifiedDiff } from "../src/engine.js";
import { runEval } from "../src/evaluate.js";
import { fixAll, sequence } from "../src/fixes.js";
import { explain, grounded } from "../src/llm.js";
import { PlanError, flatten, ops, parseDoc, vcpus } from "../src/model.js";
import { handle } from "../src/server.js";

const ids = (sid: string) => new Set(check(parseDoc(SCENARIOS[sid].text)).map((f) => f.id));
const mutate = (sid: string, fn: (d: any) => void): string => {
  const d: any = parse(SCENARIOS[sid].text);
  fn(d);
  return stringify(d);
};

test("diff is exact for one cell", () => {
  const doc = parseDoc(SCENARIOS["release-2026-12"].text);
  const got = Object.fromEntries(ops(doc.cells["cell-use1-a"], doc.changes["cell-use1-a"]).map((o) => [o.path, [o.from, o.to]]));
  assert.deepEqual(got, { "components.cell-router": ["2.4.0", "2.5.0"], "replicas.router": [8, 4] });
});

test("vCPU numbers are computed from instance classes", () => {
  const doc = parseDoc(SCENARIOS["release-2026-12"].text);
  assert.equal(vcpus(doc.cells["cell-usw2-a"].live), 72);
  const rev = review(SCENARIOS["release-2026-12"].text);
  const cell = rev.cells.find((c: any) => c.id === "cell-usw2-a");
  assert.deepEqual(cell.vcpu, { live: 72, desired: 104, quota: 96 });
  const quota = rev.findings.find((f: any) => f.code === "QUOTA_EXCEEDED");
  assert.match(quota.evidence[0].text, /104 vCPU requested/);
  assert.match(quota.evidence[0].text, /over by 8/);
});

for (const sid of Object.keys(SCENARIOS)) {
  test(`findings match the answer key: ${sid}`, () => {
    assert.deepEqual([...ids(sid)].sort(), [...SCENARIOS[sid].expected].sort());
  });
}

test("blast radius blocks the oversized wave", () => {
  const rev = review(SCENARIOS["router-all-at-once"].text);
  const blast = rev.findings.filter((f: any) => f.code === "BLAST_RADIUS");
  assert.equal(blast.length, 1);
  assert.match(blast[0].evidence[0].text, /100% of traffic/);
  assert.equal(rev.requested.waves[0].over_cap, true);
  assert.equal(rev.requested.waves[0].tenants, 29);
});

test("the cap is inclusive", () => {
  const rev = review(SCENARIOS["release-2026-12"].text);
  assert.ok(rev.requested.waves.every((w: any) => w.traffic <= 30));
  assert.equal(check(parseDoc(SCENARIOS["release-2026-12"].text)).filter((f) => f.code === "BLAST_RADIUS").length, 0);
});

test("sequence respects the cap and DR pairs and puts staging first", () => {
  const doc = parseDoc(SCENARIOS["router-all-at-once"].text);
  const waves = sequence(doc);
  assert.deepEqual(waves[0], ["cell-use1-stg"]);
  for (const w of waves) {
    assert.ok(w.reduce((a, c) => a + doc.cells[c].traffic, 0) <= 30);
    assert.ok(!w.some((c) => w.includes(doc.cells[c].dr_pair)));
  }
  assert.deepEqual(waves.flat().sort(), Object.keys(doc.cells).sort());
});

test("fixes leave no findings and each is verified", () => {
  for (const sid of ["release-2026-12", "router-all-at-once"]) {
    const doc = parseDoc(SCENARIOS[sid].text);
    assert.deepEqual(check(fixAll(doc, check(doc))), []);
    assert.ok(review(SCENARIOS[sid].text).findings.every((f: any) => f.fix.verified));
  }
});

test("partition fix uses the partition's own value", () => {
  const f = review(SCENARIOS["release-2026-12"].text).findings.find((x: any) => x.code === "PARTITION_MISMATCH");
  assert.match(f.fix.summary, /storage_type to aurora/);
  assert.match(f.fix.summary, /router_runtime to ecs-fargate/);
});

test("skew fix steps one major", () => {
  const f = review(SCENARIOS["release-2026-12"].text).findings.find((x: any) => x.code === "UPGRADE_SKEW");
  assert.match(f.fix.summary, /upgrade to PostgreSQL 15 now/);
});

test("a downgrade is a skew finding", () => {
  const rev = review(mutate("capacity-nudge", (d) => { d.changes["cell-use1-stg"].engine_major = 14; }));
  assert.deepEqual(rev.findings.map((f: any) => f.code), ["UPGRADE_SKEW"]);
  assert.ok(rev.proposed.ready);
});

test("a manual override is only flagged when touched", () => {
  assert.ok(![...ids("capacity-nudge")].some((i) => i.startsWith("UNMANAGED_DRIFT")));
});

test("input errors are named", () => {
  const cases: Record<string, (d: any) => void> = {
    region: (d) => { d.cells["cell-use1-stg"].region = "mars-north-1"; },
    dr_pair: (d) => { d.cells["cell-use1-a"].dr_pair = "cell-euw1-a"; },
    changes: (d) => { d.changes["nope"] = { x: 1 }; },
    wave: (d) => { d.rollout = { waves: [["cell-use1-stg"]] }; },
    instances: (d) => { d.changes["cell-gov-e1"]["instances.writer.class"] = "z9.huge"; },
    routing: (d) => { d.routing["tnt-001"] = "cell-missing"; },
  };
  for (const [key, fn] of Object.entries(cases)) {
    assert.throws(() => parseDoc(mutate("capacity-nudge", fn)), (e: unknown) => e instanceof PlanError && (e.message.includes(key) || key === "wave"), key);
  }
  assert.throws(() => parseDoc("[1, 2"), PlanError);
});

test("flatten builds dotted paths", () => {
  assert.deepEqual(flatten({ a: { b: 1 }, c: 2 }), { "a.b": 1, c: 2 });
});

test("routing table lists every tenant with its failover and wave", () => {
  const rev = review(SCENARIOS["release-2026-12"].text);
  assert.equal(rev.routing.length, 29);
  const t = rev.routing.find((r: any) => r.cell === "cell-gov-w1");
  assert.equal(t.failover, "cell-gov-e1");
  assert.equal(t.wave_requested, 4);
});

test("apply needs an approver", () => {
  const rev = review(SCENARIOS["release-2026-12"].text);
  assert.throws(() => apply(SCENARIOS["release-2026-12"].text, "proposed", "  ", rev.proposed.hash), ApprovalRequired);
});

test("apply of the requested plan is blocked even with approval", () => {
  assert.throws(() => apply(SCENARIOS["router-all-at-once"].text, "requested", "Ana", "x"), (e: unknown) => e instanceof Blocked && e.findings.length === 4);
});

test("apply rejects a stale plan hash", () => {
  assert.throws(() => apply(SCENARIOS["release-2026-12"].text, "proposed", "Ana", "0".repeat(16)), Blocked);
});

test("a changed document changes the plan hash", () => {
  const a = review(SCENARIOS["release-2026-12"].text).proposed.hash;
  const b = review(mutate("release-2026-12", (d) => { d.changes["cell-use1-stg"]["replicas.router"] = 3; })).proposed.hash;
  assert.notEqual(a, b);
});

test("apply of the proposed plan runs waves in order with a chained audit", () => {
  const text = SCENARIOS["release-2026-12"].text;
  const rev = review(text);
  const res = apply(text, "proposed", "Ana", rev.proposed.hash);
  const audit = res.audit;
  assert.ok(res.simulated && audit[0].action === "approve" && audit[0].actor === "Ana");
  const starts = audit.filter((e: any) => e.action === "wave-start").map((e: any) => e.target as string);
  assert.equal(starts.length, rev.proposed.waves.length);
  assert.ok(starts[0].startsWith("wave 1: cell-use1-stg"));
  assert.equal(audit[1].prev, audit[0].hash);
});

test("a clean scenario applies as requested", () => {
  const text = SCENARIOS["capacity-nudge"].text;
  const rev = review(text);
  assert.deepEqual(rev.findings, []);
  assert.deepEqual(rev.proposed.diff, []);
  assert.ok(apply(text, "requested", "Ana", rev.proposed.hash).applied);
});

test("blocked is reported before a missing approval", () => {
  assert.throws(() => apply(SCENARIOS["router-all-at-once"].text, "requested", "", "x"), Blocked);
});

test("unified diff marks added and removed lines with context", () => {
  const d = unifiedDiff("a\nb\nc\nd\n", "a\nb\nX\nd\n");
  assert.deepEqual(d, ["@@ -2,3 +2,3 @@", " b", "-c", "+X", " d"]);
  assert.deepEqual(unifiedDiff("a\n", "a\n"), []);
});

test("explanations are grounded in the computed facts", () => {
  assert.ok(grounded("Over by 8 vCPU.", "quota 96, over by 8 vCPU"));
  assert.ok(!grounded("Over by 9 vCPU.", "quota 96, over by 8 vCPU"));
  assert.ok(!grounded("", "x"));
});

test("without a gateway the template is shown and labelled", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const r = await explain("facts", "template");
  assert.equal(r.tier, "offline");
  assert.match(r.label, /template/);
});

const get = (path: string) => handle("GET", path, async () => ({}), "");
const post = (path: string, b: Record<string, unknown>) => handle("POST", path, async () => b, "");

test("health, page and scenarios", async () => {
  assert.equal((await get("/health"))[0], 200);
  assert.match(String((await get("/"))[1]), /Cell provisioning planner/);
  const sc = (await get("/api/scenarios"))[1] as { scenarios: { id: string }[] };
  assert.deepEqual(sc.scenarios.map((s) => s.id).sort(), Object.keys(SCENARIOS).sort());
});

test("review through the API, and the error cases", async () => {
  const r = (await post("/api/review", { scenario: "release-2026-12" }))[1] as any;
  assert.equal(r.findings.length, 5);
  assert.ok(r.proposed.ready);
  await assert.rejects(post("/api/review", { scenario: "nope" }), /unknown scenario/);
  await assert.rejects(post("/api/review", { text: "cells: {}" }), PlanError);
});

test("apply flow through the API", async () => {
  const h = ((await post("/api/review", { scenario: "router-all-at-once" }))[1] as any).proposed.hash;
  await assert.rejects(post("/api/apply", { scenario: "router-all-at-once", target: "requested", approver: "Ana", plan_hash: h }), Blocked);
  await assert.rejects(post("/api/apply", { scenario: "router-all-at-once", approver: "", plan_hash: h }), ApprovalRequired);
  const ok = (await post("/api/apply", { scenario: "router-all-at-once", approver: "Ana", plan_hash: h }))[1] as any;
  assert.ok(ok.applied);
});

test("explain offline is labelled", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const r = (await post("/api/explain", { scenario: "release-2026-12", kind: "plan" }))[1] as any;
  assert.equal(r.tier, "offline");
  assert.match(r.text, /7 of 7 cells change/);
  const f = (await post("/api/explain", { scenario: "release-2026-12", kind: "finding", id: "QUOTA_EXCEEDED:cell-usw2-a" }))[1] as any;
  assert.match(f.text, /104 vCPU/);
  await assert.rejects(post("/api/explain", { scenario: "release-2026-12", kind: "finding", id: "x" }), /no such finding/);
});

test("the eval passes its floors", () => {
  const res = runEval();
  assert.ok(res.passed, JSON.stringify(res.metrics));
  assert.ok(Object.values(res.scenarios).every((s: any) => s.match));
});

test("the eval fails when an answer key is wrong or the control is given a fault", () => {
  const broken: Record<string, Scenario> = { ...SCENARIOS, "release-2026-12": { ...SCENARIOS["release-2026-12"], expected: new Set(["BLAST_RADIUS:cell-use1-a"]) } };
  const r1 = runEval(broken);
  assert.ok(!r1.passed && !r1.scenarios["release-2026-12"].match);
  const faulty: Record<string, Scenario> = { ...SCENARIOS, "capacity-nudge": { ...SCENARIOS["capacity-nudge"], expected: new Set(["UPGRADE_SKEW:cell-use1-stg"]) } };
  assert.ok(!runEval(faulty).passed);
});

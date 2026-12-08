import assert from "node:assert/strict";
import { test } from "node:test";
import { judgeCanary, reconcile } from "../src/cluster.ts";
import { evaluate } from "../src/eval.ts";
import { Platform, checkCitations } from "../src/platform.ts";
import { PLANS, gate, parseAction } from "../src/policy.ts";
import { runSandboxed } from "../src/sandbox.ts";
import { server } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;

test("every eval class passes", () => {
  const { rows, pass } = evaluate();
  assert.ok(pass, JSON.stringify(rows));
  assert.equal(rows.length, 7);
});

test("lookalike hosts and unknown tools are refused", () => {
  assert.equal(gate(PLANS.acme, 0, { tool: "http_get", arg: "https://docs.acme.example@evil.example/" }).status, "blocked_egress");
  assert.equal(parseAction('{"tool":"constructor","arg":"x"}'), null);
});

test("quota and tenant isolation", async () => {
  const p = new Platform();
  p.create("borealis", "second");
  assert.throws(() => p.create("borealis", "third"), /quota/);
  await assert.rejects(p.run("borealis", "agt-1", "search", false), /no such agent/);
  assert.ok(p.state("borealis").events.every((e) => e.tenant !== "acme"));
});

test("side effects wait for approval and only the owner may approve", async () => {
  const p = new Platform();
  const r = await p.run("acme", "agt-1", "Email the summary to ops@acme.example", false);
  assert.equal(r.verdict.status, "needs_approval");
  assert.equal(r.output, "");
  await assert.rejects(p.decide("borealis", r.runId, true));
  assert.match((await p.decide("acme", r.runId, true)).output, /simulated/);
});

test("node loss reschedules every agent", () => {
  const p = new Platform();
  p.failNode();
  assert.ok(p.agents.every((a) => a.state === "running" && p.nodes.some((n) => n.id === a.node && n.healthy)));
});

test("reconcile leaves agents pending at the node ceiling", () => {
  const agents = [{ id: "a", tenant: "acme", name: "a", state: "pending" as const, node: null, restarts: 0, version: "v1" }];
  reconcile([], agents, 0);
  assert.equal(agents[0].state as string, "pending");
});

test("hibernate cuts cost and a task wakes the agent", async () => {
  const p = new Platform();
  const { before, after } = p.hibernateIdle();
  assert.ok(after < before);
  await p.run("acme", "agt-2", "search", false);
  assert.equal(p.agent("acme", "agt-2").state, "running");
});

test("bad release rolls back, good one promotes", async () => {
  const p = new Platform();
  assert.equal((await p.release(true)).serving, "v14");
  assert.equal((await p.release(false)).serving, "v15");
  assert.equal(judgeCanary({ errors: 0, total: 20, p95Ms: 100 }, { errors: 0, total: 20, p95Ms: 200 }).promote, false);
});

test("the memory limit kills only the sandbox", async () => {
  const r = await runSandboxed(32, true);
  assert.equal(r.killed, "memory");
  assert.ok((await runSandboxed(32, false)).ok);
});

test("incident drafts must cite real events", async () => {
  assert.equal(checkCitations("node died [e9]", ["e1"]).ok, false);
  assert.equal(checkCitations("node died", ["e1"]).ok, false);
  const p = new Platform();
  await assert.rejects(p.incident(false), /no incident/);
  p.failNode();
  const i = await p.incident(false);
  assert.ok(checkCitations(i.summary, i.evidence.map((e) => e.id)).ok);
});

test("http surface", async () => {
  await new Promise<void>((ok) => server.listen(0, ok));
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  const get = (path: string, init?: RequestInit) => fetch(base + path, init);
  assert.equal((await get("/health")).status, 200);
  assert.match(await (await get("/")).text(), /control plane/);
  assert.equal((await get("/api/run", { method: "POST", body: "{" })).status, 400);
  assert.equal((await get("/api/manifest?agent=agt-1", { headers: { "x-tenant": "borealis" } })).status, 404);
  assert.equal((await get("/api/state", { headers: { "x-tenant": "__proto__" } })).status, 404);
  server.close();
});

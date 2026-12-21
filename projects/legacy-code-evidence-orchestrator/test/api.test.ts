import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { createApp, startServer } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;

let server: Server;
let base = "";

before(async () => {
  const app = createApp();
  server = await startServer(app, 0);
  const port = (server.address() as AddressInfo).port;
  base = `http://127.0.0.1:${port}`;
});

after(() => {
  server.close();
});

test("health returns 200 with the gateway flag", async () => {
  const r = await fetch(`${base}/health`);
  assert.equal(r.status, 200);
  const body = (await r.json()) as { status: string; llm_gateway: boolean };
  assert.equal(body.status, "ok");
  assert.equal(body.llm_gateway, false);
});

test("index page speaks to the legacy-codebase problem and has the guided buttons", async () => {
  const r = await fetch(`${base}/`);
  assert.equal(r.status, 200);
  assert.match(r.headers.get("content-type") ?? "", /text\/html/);
  const html = await r.text();
  assert.match(html, /Legacy codebase evidence orchestrator/);
  assert.match(html, /id="tryit"/);
  assert.match(html, /legacy benefits-claims codebase/);
});

test("meta lists samples, reusable patterns and tools", async () => {
  const meta = (await (await fetch(`${base}/api/meta`)).json()) as {
    samples: { id: string; label: string; question: string }[];
    patterns: { id: string; steps: unknown[] }[];
    tools: { name: string }[];
    corpus: { files: number };
  };
  assert.equal(meta.samples.length, 5);
  assert.deepEqual(meta.patterns.map((p) => p.id), ["retrieve-verify-answer", "impact-analysis", "table-lookup"]);
  assert.ok(meta.tools.some((t) => t.name === "lookup_procedure_rule"));
  assert.equal(meta.corpus.files, 11);
});

test("ask runs the agents and approve records a hash-chained audit entry", async () => {
  const ask = await fetch(`${base}/api/ask`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question: "If we change how the deductible resets at the policy year boundary, what else is affected?" }),
  });
  assert.equal(ask.status, 200);
  const run = (await ask.json()) as { runId: string; approval: { status: string }; audit: { n: number; hash: string }[] };
  assert.equal(run.approval.status, "pending");
  assert.equal(run.audit.length, 1);

  const bad = await fetch(`${base}/api/approve`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ runId: run.runId, approver: "", decision: "approve" }),
  });
  assert.equal(bad.status, 400);

  const ok = await fetch(`${base}/api/approve`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ runId: run.runId, approver: "Reviewer One", decision: "approve" }),
  });
  assert.equal(ok.status, 200);
  const done = (await ok.json()) as { approval: { status: string; approver: string }; audit: { n: number; hash: string }[] };
  assert.equal(done.approval.status, "approved");
  assert.equal(done.approval.approver, "Reviewer One");
  assert.equal(done.audit.length, 2);
  assert.notEqual(done.audit[0].hash, done.audit[1].hash);

  const again = await fetch(`${base}/api/approve`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ runId: run.runId, approver: "Reviewer Two", decision: "reject" }),
  });
  assert.equal(again.status, 400);
});

test("ask rejects an empty or oversized question", async () => {
  const empty = await fetch(`${base}/api/ask`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question: "  " }) });
  assert.equal(empty.status, 400);
  const big = await fetch(`${base}/api/ask`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question: "x".repeat(600) }) });
  assert.equal(big.status, 400);
});

test("eval endpoint reports the gate for both modes", async () => {
  const normal = (await (await fetch(`${base}/api/eval`)).json()) as { gate: { pass: boolean } };
  assert.equal(normal.gate.pass, true);
  const degraded = (await (await fetch(`${base}/api/eval?mode=degraded`)).json()) as { gate: { pass: boolean }; degraded: string };
  assert.equal(degraded.gate.pass, false);
  assert.equal(degraded.degraded, "stale-index");
});

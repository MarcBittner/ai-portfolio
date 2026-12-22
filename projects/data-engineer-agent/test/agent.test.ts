import assert from "node:assert/strict";
import { test } from "node:test";
import { reverseEtl } from "../src/actions.js";
import { createApp } from "../src/app.js";
import { decide, draftPipeline, investigate, parsePlan } from "../src/agent.js";
import { checkSql } from "../src/guard.js";
import type { Model } from "../src/model.js";
import { createWarehouse } from "../src/warehouse.js";

const model: Model = async (system) => ({ text: system.startsWith("You plan") ? '["detect_customers","detect_orders","trace_impact"]' : "Orders fell.", tier: "test", label: "test" });

test("a valid model plan is used and traced", async () => {
  const run = await investigate(createWarehouse("volume_drop"), "volume_drop", model);
  assert.equal(run.plannedBy, "model");
  assert.equal(run.anomalies[0]!.kind, "volume");
  assert.ok(run.impact.some((i) => i.name === "exec_revenue_dashboard"));
});

test("a failing model falls back to the rule plan", async () => {
  const run = await investigate(createWarehouse("volume_drop"), "volume_drop", async () => Promise.reject(new Error("down")));
  assert.equal(run.plannedBy, "rules");
  assert.equal(run.anomalies.length, 1);
  assert.equal(parsePlan('["trace_impact"]'), null);
});

test("the sync cannot resume while checks fail, and is idempotent after repair", async () => {
  const db = createWarehouse("null_spike");
  const run = await investigate(db, "null_spike", model);
  const id = (a: string) => run.proposals.find((p) => p.action === a)!.id;
  assert.throws(() => decide(db, run, id("resume_sync"), "admin", true), /still fails/);
  decide(db, run, id("pause_sync"), "operator", true);
  assert.equal(reverseEtl(db), 0);
  decide(db, run, id("reload_batch"), "admin", true);
  decide(db, run, id("resume_sync"), "admin", true);
  assert.equal(reverseEtl(db), 0);
  assert.throws(() => decide(db, run, id("resume_sync"), "admin", true), /already decided/);
});

test("subqueries cannot widen the read scope", () => {
  const db = createWarehouse("healthy");
  assert.equal(checkSql(db, "SELECT id FROM raw_orders WHERE id IN (SELECT customer_id FROM \"crm_contacts\")").ok, false);
  assert.equal(checkSql(db, "SELECT plan, COUNT(*) AS n FROM dim_customers GROUP BY plan").ok, true);
});

test("HTTP: incident, refusal, approval, and session isolation", async (t) => {
  const app = createApp(model, new URL("../../public/", import.meta.url));
  await new Promise<void>((r) => app.listen(0, r));
  t.after(() => app.close());
  const base = `http://127.0.0.1:${(app.address() as { port: number }).port}`;
  const call = (path: string, sid: string, data?: unknown) =>
    fetch(base + path, { method: data ? "POST" : "GET", headers: { "x-session": sid }, body: data ? JSON.stringify(data) : undefined });
  assert.equal((await call("/health", "")).status, 200);
  assert.equal((await call("/", "")).status, 200);
  const started = (await (await call("/api/incidents", "session-aaaa", { scenario: "schema_drift" })).json()) as any;
  const run = (await (await call(`/api/runs/${started.id}`, "session-aaaa")).json()) as any;
  const proposalId = run.proposals.find((p: any) => p.action === "apply_column_mapping").id;
  assert.equal((await call(`/api/runs/${run.id}/decisions`, "session-aaaa", { proposalId, role: "operator", approve: true })).status, 403);
  assert.equal((await call(`/api/runs/${run.id}`, "session-bbbb")).status, 404);
  const ok = await call(`/api/runs/${run.id}/decisions`, "session-aaaa", { proposalId, role: "admin", approve: true });
  assert.equal(((await ok.json()) as any).anomalies.length, 0);
  assert.equal((await call("/api/incidents", "session-aaaa", { scenario: "__proto__" })).status, 400);
});

test("without a model the pipeline template matches the request", async () => {
  const run = await draftPipeline(createWarehouse("healthy"), "Revenue and order count by plan", async () => Promise.reject(new Error("down")));
  assert.equal(run.draft!.source, "template");
  assert.match(run.draft!.sql, /GROUP BY plan/);
});

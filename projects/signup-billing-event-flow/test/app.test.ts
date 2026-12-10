import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { failureTable, openDb, runScenario } from "../src/flow.ts";
import { rfc } from "../src/rfc.ts";
import { createApp } from "../src/server.ts";
import { dashboard, recommend, simulate } from "../src/sim.ts";
import { BAD_DRAFT, check, facts, template } from "../src/summary.ts";

test("with protections on, every failure ends correct", async () => {
  const db = await openDb();
  for (const row of await failureTable(db)) assert.ok(row.on.ok, `${row.name}: ${row.on.verdict}`);
});

test("with protections off, the retries charge twice and the crash loses the charge", async () => {
  const db = await openDb();
  for (const fault of ["double_click", "processor_timeout", "publish_twice", "worker_crash"] as const)
    assert.equal((await runScenario(db, fault, false)).charges, 2, fault);
  assert.equal((await runScenario(db, "crash_before_publish", false)).charges, 0);
});

test("a declined card is never charged and lands on the dead-letter list", async () => {
  const out = await runScenario(await openDb(), "card_declined", true);
  assert.deepEqual([out.charges, out.active, out.dead_letters], [0, 0, 1]);
});

test("the simulation is repeatable and the queue is the simplest design that meets the targets", () => {
  assert.deepEqual(simulate("queue", "spike"), simulate("queue", "spike"));
  const results = dashboard();
  assert.equal(recommend(results).pick?.id, "queue");
  assert.ok(results.find((r) => r.design === "inline" && r.profile === "spike")!.error_pct > 10);
  assert.ok(results.find((r) => r.design === "queue" && r.profile === "spike")!.peak_backlog > 0);
});

test("the proposal quotes the measured numbers", () => {
  const spike = simulate("inline", "spike");
  assert.ok(rfc().problem.includes(`${spike.error_pct}%`));
});

test("the draft check passes the true summary and rejects invented numbers and other picks", () => {
  const source = facts();
  assert.deepEqual(check(template(), source), []);
  assert.ok(check(BAD_DRAFT, source).length >= 3);
  assert.deepEqual(check("We recommend the outbox and queue because it saves 87% of costs every year.", source), ["the number 87 is not in the measured results"]);
});

test("the server answers and refuses an unknown scenario", async () => {
  const app = await createApp();
  await new Promise<void>((r) => app.listen(0, r));
  const base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.equal((await fetch(`${base}/api/run`, { method: "POST", body: '{"scenario":"nope"}' })).status, 400);
  const run = await (await fetch(`${base}/api/run`, { method: "POST", body: '{"scenario":"processor_timeout"}' })).json() as { ok: boolean };
  assert.ok(run.ok);
  app.close();
});

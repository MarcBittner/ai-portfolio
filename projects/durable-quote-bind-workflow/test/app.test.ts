import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { bucket, cutover } from "../src/cutover.ts";
import { openDb } from "../src/db.ts";
import { evaluate } from "../src/evaluate.ts";
import { CHANGES, runGate } from "../src/gate.ts";
import { amounts, checkModel, intake, readByRules } from "../src/intake.ts";
import { premiumCents } from "../src/rating.ts";
import { find, runOn, SAMPLE } from "../src/scenarios.ts";
import { createApp } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = async (path: string, body: unknown) =>
  (await fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })).json();

test("the durable workflow is correct in every failure scenario", async () => {
  const report = await evaluate(await openDb());
  assert.equal(report.passed, report.total, JSON.stringify(report.rows));
});

test("the event chain double-charges or strands money where expected", async () => {
  const db = await openDb();
  const bad = { duplicate: "card charged 2 times", "lost-reply": "card charged 2 times", crash: "card charged 2 times", rejected: "customer charged with no policy and no refund" };
  for (const [id, problem] of Object.entries(bad)) {
    const o = await runOn(db, "legacy", find(id)!);
    assert.ok(o.problems.includes(problem), `${id}: ${o.problems}`);
  }
  for (const id of ["happy", "outage", "declined"]) assert.equal((await runOn(db, "legacy", find(id)!)).pass, true, id);
});

test("a crashed workflow resumes from its journal and charges once", async () => {
  const o = await runOn(await openDb(), "durable", find("crash")!);
  assert.equal(o.captured, 1);
  assert.equal(o.chargeCalls, 2);
  assert.ok(o.trace.some((t) => t.event === "same key: original charge returned"));
  assert.ok(o.trace.some((t) => /replayed validate, rate from the journal/.test(t.detail)));
});

test("a rejected bind is refunded", async () => {
  const o: any = await runOn(await openDb(), "durable", find("rejected")!);
  assert.equal(o.refunded, 1);
  assert.equal(o.workflow.status, "compensated");
  assert.deepEqual(o.workflow.journal.map((j: any) => j.step), ["validate", "rate", "charge", "refund"]);
});

test("the gate blocks three unsafe changes and ships the safe one", async () => {
  const db = await openDb();
  const verdicts: Record<string, string> = {};
  for (const c of CHANGES) verdicts[c.id] = (await runGate(db, c.id))!.verdict;
  assert.deepEqual(verdicts, { "fresh-key": "blocked", "retry-all": "blocked", "no-refund": "blocked", "backoff-cap": "ship" });
  const retry = await runGate(db, "retry-all");
  assert.ok(retry!.rows.find((r) => r.id === "declined")!.problems[0].startsWith("a declined card was tried 5 times"));
});

test("premiums are deterministic and declines come from code", () => {
  assert.equal(premiumCents(SAMPLE), 7596);
  assert.equal(premiumCents({ ...SAMPLE, term: "year" }), 84400);
  assert.throws(() => premiumCents({ ...SAMPLE, state: "LA" }), /not filed in LA/);
});

test("rules read a plain request; model fields the text does not support are replaced", () => {
  const text = "I run a two-person house cleaning business in Austin. We bring in about $180k a year and need coverage for a month.";
  const rules = readByRules(text);
  assert.deepEqual([rules.class.value, rules.state.value, rules.revenue.value, rules.term.value], ["cleaning", "TX", 180000, "month"]);
  assert.deepEqual(amounts("revenue 1.2 million, deposit $500"), [1200000, 500]);
  const checked = checkModel(text, '{"class":"contractor","state":"CA","revenue":250000,"term":"month"}', rules);
  assert.equal(checked.class.value, "cleaning");
  assert.equal(checked.state.value, "TX");
  assert.equal(checked.revenue.value, 180000);
  assert.equal(checked.term.from, "model");
});

test("intake without a model labels the rules and declines an unfiled state", async () => {
  const r = await intake("Food truck in New Orleans selling tacos, about 250k in sales, yearly coverage please.", true);
  assert.match(r.source, /keyword rules \(no model configured\)/);
  assert.match(String(r.decline), /not filed in LA/);
});

test("cutover routing is sticky and rollback sends everything to the chain", async () => {
  assert.equal(bucket("bind-007"), bucket("bind-007"));
  const db = await openDb();
  const none = await cutover(db, 0);
  assert.equal(none.tally.durable.requests, 0);
  assert.ok(none.tally.legacy.wrong > 0);
  const all = await cutover(db, 100);
  assert.equal(all.tally.durable.wrong, 0);
});

test("MCP bind with the same key returns the same workflow and charges once", async () => {
  const args = { idempotency_key: "agent-test-1", class: "consultant", state: "WA", revenue: 95000, term: "year" };
  const call = (id: number) => post("/mcp", { jsonrpc: "2.0", id, method: "tools/call", params: { name: "bind_policy", arguments: args } });
  const a = JSON.parse((await call(1)).result.content[0].text);
  const b = JSON.parse((await call(2)).result.content[0].text);
  assert.equal(a.status, "completed");
  assert.equal(a.workflow_id, b.workflow_id);
  assert.equal(b.new_workflow, false);
  const list = await post("/mcp", { jsonrpc: "2.0", id: 3, method: "tools/list" });
  assert.deepEqual(list.result.tools.map((t: any) => t.name), ["get_quote", "bind_policy", "get_workflow"]);
});

test("HTTP endpoints answer", async () => {
  assert.equal((await fetch(base + "/health")).status, 200);
  const run = await post("/api/run", { scenario: "lost-reply" });
  assert.equal(run.durable.pass, true);
  assert.equal(run.legacy.pass, false);
  const gate = await post("/api/gate", { change: "no-refund" });
  assert.equal(gate.verdict, "blocked");
  assert.match(gate.explanation.reason, /customer charged with no policy/);
  assert.equal(gate.explanation.review, null);
});

import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { openDb } from "../src/db.ts";
import { evaluate } from "../src/evaluate.ts";
import { sign } from "../src/engine.ts";
import { runScenario, SAMPLE } from "../src/scenarios.ts";
import { createApp } from "../src/server.ts";
import { approve, gate, parseProposal, rules } from "../src/triage.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
  fetch(base + path, { method: "POST", headers, body: typeof body === "string" ? body : JSON.stringify(body) });

test("every scenario files the expected number of returns with protections on", async () => {
  const report = await evaluate(await openDb());
  assert.equal(report.passed, report.total, JSON.stringify(report.rows));
});

test("without protections, replays and blind retries file twice", async () => {
  const db = await openDb();
  for (const [id, n] of [["replay", 3], ["new-id", 2], ["lost-reply", 2], ["crash", 2], ["changed", 2]] as const)
    assert.equal((await runScenario(db, id, false))!.result.returns, n, id);
});

test("a changed amount is flagged for amendment", async () => {
  const { result } = (await runScenario(await openDb(), "changed", true))!;
  assert.equal(result.filings[0].needs_amendment, true);
  assert.equal(result.filings[0].tax_cents, SAMPLE.tax_cents);
});

test("dead letter: blind retry is refused, approved fix files once", async () => {
  const { engine, result } = (await runScenario(await openDb(), "bad-data", true))!;
  const dead = result.filings[0];
  assert.equal(dead.status, "dead");
  assert.equal(rules(dead).action, "use_tax_id_on_record");
  assert.equal(gate(dead, "retry").allowed, false);
  assert.equal((await approve(engine, dead.id, "retry")).applied, false);
  assert.equal((await approve(engine, dead.id, "use_tax_id_on_record")).applied, true);
  assert.equal((await approve(engine, dead.id, "use_tax_id_on_record")).applied, false);
  assert.equal(await engine.returnsAtAuthority(), 1);
});

test("model output outside the allowed actions is discarded", () => {
  assert.equal(parseProposal('{"action":"delete_filing","reason":"x"}', "m"), null);
  assert.equal(parseProposal("sure thing", "m"), null);
  assert.equal(parseProposal('ok {"action":"retry","reason":"503"}', "m")?.action, "retry");
  assert.equal(parseProposal('{"action": escalate, "reason": "unsure"}', "m")?.action, "escalate");
});

test("webhook endpoint checks the signature and ignores repeats", async () => {
  await post("/api/run", { scenario: "forged" });
  const body = JSON.stringify(SAMPLE);
  assert.equal((await post("/webhooks/billing", body, { "x-signature": "nope" })).status, 401);
  const send = async () => (await (await post("/webhooks/billing", body, { "x-signature": sign(body) })).json()).result;
  assert.equal(await send(), "queued");
  assert.equal(await send(), "duplicate delivery");
  assert.equal((await (await fetch(base + "/v1/filings")).json()).data.length, 1);
});

test("MCP server lists tools and reads filings", async () => {
  await post("/api/run", { scenario: "replay" });
  const call = async (method: string, params?: object) => (await post("/mcp", { jsonrpc: "2.0", id: 1, method, params })).json();
  assert.equal((await call("tools/list")).result.tools.length, 2);
  const out = await call("tools/call", { name: "list_filings", arguments: { status: "filed" } });
  assert.equal(JSON.parse(out.result.content[0].text).length, 1);
  assert.equal((await call("tools/call", { name: "delete_filing" })).error.code, -32602);
});

test("triage over HTTP falls back to rules without a model", async () => {
  await post("/api/run", { scenario: "bad-data" });
  const t = await (await post("/api/triage", { model: true })).json();
  assert.equal(t.action, "use_tax_id_on_record");
  assert.match(t.source, /rules/);
  const done = await (await post("/api/approve", { filing: t.filing, action: t.action })).json();
  assert.equal(done.returns, 1);
});

test("large and unknown requests are refused", async () => {
  assert.equal((await post("/webhooks/billing", "x".repeat(20_000))).status, 413);
  assert.equal((await post("/api/run", { scenario: "nope" })).status, 404);
});

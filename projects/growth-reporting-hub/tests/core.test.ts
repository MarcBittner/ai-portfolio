import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { createApp } from "../src/app.ts";
import { appendChunk, applySync, assets, OffsetError, startUpload, syncPlan } from "../src/creative.ts";
import { ROWS } from "../src/data.ts";
import { execute, connectors, monitor, runNow } from "../src/integrations.ts";
import { handleMcp } from "../src/mcp.ts";
import { checkCopy } from "../src/copy.ts";
import { projection, report, scopeFor, ScopeError } from "../src/reports.ts";
import { createShare, getShare } from "../src/share.ts";

delete process.env.LLM_GATEWAY_URL;
const c1 = scopeFor("c1");

test("report lines add up to the raw rows in scope", () => {
  const raw = ROWS.filter((r) => r.clientId === "c1");
  const last30 = [...new Set(raw.map((r) => r.date))].sort().slice(-30);
  const want = raw.filter((r) => last30.includes(r.date)).reduce((s, r) => s + r.spend, 0);
  for (const groupBy of ["CHANNEL", "APP", "CREATIVE", "DAY"] as const)
    assert.equal(report(c1, { groupBy, days: 30 }).reduce((s, l) => s + l.spend, 0), want, groupBy);
});

test("a client cannot read another client's app", () => {
  assert.throws(() => report(c1, { groupBy: "CHANNEL", appId: "a3", days: 30 }), ScopeError);
  assert.throws(() => scopeFor("nobody"), ScopeError);
});

test("projection reaches month end and the band contains the forecast", () => {
  const p = projection(c1, null);
  assert.equal(p.forecast[p.forecast.length - 1].date, "2026-12-31");
  for (const f of p.forecast) assert.ok(f.low <= f.spend && f.spend <= f.high);
  assert.ok(p.monthEndTotal > p.monthToDate);
});

test("a share link freezes the client scope and can hide revenue", () => {
  const token = createShare(c1, { groupBy: "CHANNEL", days: 30 }, true);
  const s = getShare(token)!;
  assert.equal(s.scope.clientId, "c1");
  const lines = report(s.scope, s.view);
  assert.ok(lines.every((l) => l.revenue === null && l.roas === null));
  assert.equal(getShare("nope"), undefined);
});

test("chunked upload enforces order, resumes, and checksums the whole file", () => {
  const data = Buffer.from(Array.from({ length: 700_000 }, (_, i) => (i * 7) & 255));
  const u = startUpload("k1", "resume_test.mp4", data.length);
  appendChunk(u.id, 0, data.subarray(0, 262144));
  assert.throws(() => appendChunk(u.id, 500000, data.subarray(500000)), (e) => e instanceof OffsetError && e.expected === 262144);
  appendChunk(u.id, 262144, data.subarray(262144, 524288));
  const done = appendChunk(u.id, 524288, data.subarray(524288));
  assert.equal(done.done, true);
  assert.equal(done.sha256, createHash("sha256").update(data).digest("hex"));
  assert.ok(assets.some((a) => a.id === done.assetId && a.origin === "upload"));
  assert.throws(() => startUpload("k1", "../etc/passwd", 10));
});

test("folder sync imports new files and updates changed ones, then is a no-op", () => {
  const plan = syncPlan("k1");
  assert.ok(plan.added.includes("winddown_30s_cut.mp4") && plan.changed.includes("winddown_static.png"));
  applySync("k1");
  const again = syncPlan("k1");
  assert.deepEqual([again.added, again.changed], [[], []]);
});

test("rate limits retry with doubling waits; expired credentials do not retry", () => {
  const t1 = connectors.find((c) => c.id === "t1")!;
  const r = execute(t1, 1, "x", "r");
  assert.deepEqual([r.status, r.attempts, r.backoffMs], ["SUCCESS", 3, [1000, 2000]]);
  const s1 = connectors.find((c) => c.id === "s1")!;
  const f = execute(s1, 12, "x", "r");
  assert.deepEqual([f.status, f.attempts, f.backoffMs], ["FAILED", 1, []]);
  assert.equal(execute(connectors.find((c) => c.id === "n2")!, 2, "x", "r").status, "PARTIAL");
});

test("monitor flags the failing feed and a run adds to history", () => {
  const m = monitor();
  assert.equal(m.find((c) => c.id === "s1")!.state, "FAILING");
  assert.equal(m.find((c) => c.id === "n1")!.state, "HEALTHY");
  const before = monitor().find((c) => c.id === "n1")!;
  runNow("n1");
  assert.ok(monitor().find((c) => c.id === "n1")!.lastRun.id !== before.lastRun.id);
});

test("ad copy checks reject long lines and banned claims", () => {
  assert.equal(checkCopy("Fall asleep faster tonight.").ok, true);
  assert.equal(checkCopy("x".repeat(91)).ok, false);
  assert.equal(checkCopy("A guaranteed cure for insomnia").ok, false);
});

test("mcp lists tools and scopes calls to the caller's client", () => {
  const list = handleMcp({ jsonrpc: "2.0", id: 1, method: "tools/list" }, "c1") as any;
  assert.deepEqual(list.result.tools.map((t: any) => t.name), ["get_performance", "get_spend_projection", "list_integrations"]);
  const bad = handleMcp({ id: 2, method: "tools/call", params: { name: "get_performance", arguments: { groupBy: "CHANNEL", appId: "a3" } } }, "c1") as any;
  assert.equal(bad.result.isError, true);
  const good = handleMcp({ id: 3, method: "tools/call", params: { name: "get_performance", arguments: { groupBy: "CHANNEL" } } }, "c1") as any;
  assert.equal(JSON.parse(good.result.content[0].text).length, 4);
});

test("http: graphql report, scoped error, health", async () => {
  const server = createApp("/nonexistent").listen(0);
  const base = `http://127.0.0.1:${(server.address() as any).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const q = (client: string, query: string) =>
      fetch(`${base}/graphql`, { method: "POST", headers: { "content-type": "application/json", "x-client": client }, body: JSON.stringify({ query }) }).then((r) => r.json()) as Promise<any>;
    const ok = await q("c1", '{ report(view:{groupBy:CHANNEL, days:30}){ label spend } }');
    assert.equal(ok.data.report.length, 4);
    const denied = await q("c1", '{ report(view:{groupBy:CHANNEL, appId:"a3", days:30}){ label } }');
    assert.match(denied.errors[0].message, /not in this client's scope/);
    const up = await q("c1", 'mutation { startUpload(conceptId:"k1", name:"http_chunk.mp4", size:5){ id } }');
    const put = await fetch(`${base}/upload/${up.data.startUpload.id}?offset=0`, { method: "PUT", body: Buffer.from("hello") });
    assert.deepEqual([put.status, (await put.json()).done], [200, true]);
    const otherConcepts = await q("c2", "{ concepts { id } }");
    assert.deepEqual(otherConcepts.data.concepts.map((c: any) => c.id), ["k3"]);
  } finally {
    server.close();
  }
});

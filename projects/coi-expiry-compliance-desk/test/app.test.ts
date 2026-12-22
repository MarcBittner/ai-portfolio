import { globSync } from "node:fs";
import { TEST_TARGET } from "../src/testrun.ts";
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { runBench } from "../src/bench.ts";
import { generate } from "../src/data.ts";
import { createApp } from "../src/server.ts";
import { execute, STRATEGIES, summaryPipeline } from "../src/schema.ts";
import { buildWorld } from "../src/world.ts";

const world = buildWorld("2026-12-20", 30, 4);
const PAGE = `{ vendors(tenantId: "t-county", first: 12) { total items { id status findings { coverage status } certificates { id } } } }`;

test("the Tests tab points node at real test files", () => {
  assert.ok(globSync(TEST_TARGET, { cwd: new URL("../", import.meta.url).pathname }).length >= 2);
});

test("generated data is deterministic", () => {
  assert.deepEqual(generate("2026-12-20", 5, 2).certificates, generate("2026-12-20", 5, 2).certificates);
});

test("every loader strategy returns the same answer", async () => {
  const [a, b, c] = await Promise.all(STRATEGIES.map((s) => execute(world, s, PAGE)));
  assert.equal(a.errors, undefined);
  assert.deepEqual(a.data, b.data);
  assert.deepEqual(b.data, c.data);
});

test("naive issues one query per vendor, batched one, indexed one per vendor over its own documents", async () => {
  const counts: Record<string, { queries: number; scanned: number }> = {};
  for (const s of STRATEGIES) {
    world.certificates.resetStats();
    await execute(world, s, `{ vendors(tenantId: "t-county", first: 12) { items { status } } }`);
    counts[s] = { queries: world.certificates.stats.queries, scanned: world.certificates.stats.docsScanned };
  }
  assert.equal(counts.naive.queries, 12);
  assert.equal(counts.batched.queries, 1);
  assert.equal(counts.indexed.queries, 12);
  assert.ok(counts.indexed.scanned < counts.batched.scanned);
  assert.equal(counts.naive.scanned, 12 * world.certificates.docs.length);
});

test("status filter and pagination are consistent", async () => {
  const all = await execute(world, "indexed", `{ summary(tenantId: "t-county") { total counts { status count } } }`);
  const counts = (all.data as any).summary.counts as { status: string; count: number }[];
  assert.equal(counts.reduce((n, c) => n + c.count, 0), 30);
  const target = counts[0];
  const filtered = await execute(world, "indexed", `{ vendors(tenantId: "t-county", status: "${target.status}", first: 50) { total items { status } } }`);
  const v = (filtered.data as any).vendors;
  assert.equal(v.total, target.count);
  assert.ok(v.items.every((i: any) => i.status === target.status));
  const p2 = await execute(world, "indexed", `{ vendors(tenantId: "t-county", first: 10, after: 25) { total items { id } } }`);
  assert.equal((p2.data as any).vendors.items.length, 5);
});

test("page size is capped", async () => {
  const r = await execute(world, "indexed", `{ vendors(tenantId: "t-county", first: 500) { items { id } } }`);
  assert.equal((r.data as any).vendors.items.length, 30);
  const big = buildWorld("2026-12-20", 80, 1);
  const r2 = await execute(big, "indexed", `{ vendors(tenantId: "t-county", first: 500) { items { id } } }`);
  assert.equal((r2.data as any).vendors.items.length, 50);
});

test("the expiry pipeline keeps only the latest certificate per vendor and coverage", () => {
  const rows = world.certificates.aggregate(summaryPipeline("t-county", "2026-12-20", 3650)) as { _id: { vendorId: string; coverage: string }; expiresOn: string }[];
  const keys = rows.map((r) => `${r._id.vendorId}|${r._id.coverage}`);
  assert.equal(new Set(keys).size, keys.length);
  const first = rows[0];
  const latest = world.certificates.docs.filter((c) => c.vendorId === first._id.vendorId && c.coverage === first._id.coverage).map((c) => c.expiresOn).sort().at(-1);
  assert.equal(first.expiresOn, latest);
});

test("a renewal request is recorded, an unknown coverage is refused", async () => {
  const ok = await execute(world, "indexed", `mutation { requestRenewal(vendorId: "t-county-v1", coverage: "GL") { message } }`);
  assert.match((ok.data as any).requestRenewal.message, /Nothing is sent/);
  const bad = await execute(world, "indexed", `mutation { requestRenewal(vendorId: "t-county-v1", coverage: "DENTAL") { message } }`);
  assert.match(bad.errors![0].message, /Unknown coverage/);
});

test("the benchmark reports every strategy and the indexed read scans least", async () => {
  const { rows } = await runBench(world);
  assert.deepEqual(rows.map((r) => r.strategy), ["naive", "batched", "indexed", "aggregation"]);
  const by = Object.fromEntries(rows.map((r) => [r.strategy, r]));
  assert.ok(by.indexed.docsScanned < by.batched.docsScanned && by.batched.docsScanned <= by.naive.docsScanned);
});

let server: Server;
let base = "";
before(async () => {
  server = createApp().listen(0);
  await new Promise((r) => server.once("listening", r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

test("health, graphql over HTTP and bad input", async () => {
  assert.equal((await fetch(`${base}/health`)).status, 200);
  const r = await fetch(`${base}/graphql`, { method: "POST", body: JSON.stringify({ query: "{ tenants { id } }" }) });
  assert.equal(((await r.json()) as any).data.tenants.length, 3);
  assert.equal((await fetch(`${base}/graphql`, { method: "POST", body: "{" })).status, 400);
  assert.equal((await fetch(`${base}/graphql`, { method: "POST", body: JSON.stringify({ query: "x".repeat(9000) }) })).status, 413);
  assert.equal((await fetch(`${base}/nope`)).status, 404);
});

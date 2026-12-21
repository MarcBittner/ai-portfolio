import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { buildApp } from "../src/app.ts";

let base = "";
const now = 5_000_000;
const app = buildApp(() => now);
before(async () => {
  await new Promise<void>((r) => app.server.listen(0, "127.0.0.1", r));
  base = `http://127.0.0.1:${(app.server.address() as AddressInfo).port}`;
});
after(() => app.server.close());

const call = (method: string, path: string, token?: string, body?: unknown, key?: string) =>
  fetch(base + path, {
    method,
    headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), ...(key ? { "idempotency-key": key } : {}), "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });

test("health is open; the API needs a token", async () => {
  assert.equal((await call("GET", "/health")).status, 200);
  assert.equal((await call("GET", "/api/cases")).status, 401);
  assert.equal((await call("POST", "/api/scan", "wrong", {})).status, 401);
});

test("a member scan is confined to their own account and opens a case for each listing", async () => {
  const r = await call("POST", "/api/scan", "demo-alice", { memberId: "bob-cfo" });
  const rep = (await r.json()) as { memberId: string; results: { status: string }[] };
  assert.equal(rep.memberId, "alice-ceo");
  assert.equal(rep.results.filter((x) => x.status === "listed").length, 2);
  app.pipeline.tick();
  const cases = (await (await call("GET", "/api/cases", "demo-alice")).json()) as { member_id: string }[];
  assert.equal(cases.length, 2);
  assert.ok(cases.every((c) => c.member_id === "alice-ceo"));
  const bobCases = (await (await call("GET", "/api/cases", "demo-bob")).json()) as unknown[];
  assert.equal(bobCases.length, 0);
});

test("a repeat scan inside the cache window is served from cache and opens no duplicate cases", async () => {
  const rep = (await (await call("POST", "/api/scan", "demo-alice", {})).json()) as { cached: boolean };
  assert.equal(rep.cached, true);
  app.pipeline.tick();
  const cases = (await (await call("GET", "/api/cases", "demo-alice")).json()) as unknown[];
  assert.equal(cases.length, 2);
});

test("only an analyst can break a source or read scanner state", async () => {
  assert.equal((await call("POST", "/api/brokers/people-search-a/fail", "demo-alice")).status, 403);
  assert.equal((await call("GET", "/api/scan/state", "demo-bob")).status, 403);
  assert.equal((await call("POST", "/api/brokers/people-search-a/fail", "demo-analyst")).status, 200);
  assert.equal((await call("POST", "/api/brokers/nope/fail", "demo-analyst")).status, 404);
  await call("POST", "/api/brokers/people-search-a/recover", "demo-analyst");
});

test("ingest requires an Idempotency-Key and refuses another member's account", async () => {
  const body = { memberId: "bob-cfo", kind: "breached_credential", value: "bob@acme.example", source: "feed" };
  assert.equal((await call("POST", "/api/events", "demo-bob", body)).status, 400);
  assert.equal((await call("POST", "/api/events", "demo-alice", body, "k1")).status, 403);
  assert.equal((await call("POST", "/api/events", "demo-bob", body, "k1")).status, 202);
  const replay = await call("POST", "/api/events", "demo-bob", body, "k1");
  assert.equal(replay.status, 200);
  assert.equal(replay.headers.get("idempotent-replay"), "true");
});

import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { buildApp } from "../src/app.ts";

let base = "";
let now = 5_000_000;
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

const alice = { memberId: "alice-ceo", kind: "breached_credential", value: "alice@acme.example", source: "feed" };
const bob = { memberId: "bob-cfo", kind: "exposed_home_address", value: "9 Elm St, Austin, TX", source: "scan" };

test("health is open and everything else needs a token", async () => {
  assert.equal((await call("GET", "/health")).status, 200);
  assert.equal((await call("GET", "/api/cases")).status, 401);
  assert.equal((await call("GET", "/api/cases", "wrong")).status, 401);
});

test("ingest requires a key, answers 202 then 200 on replay, 422 on conflict", async () => {
  assert.equal((await call("POST", "/api/events", "demo-analyst", alice)).status, 400);
  assert.equal((await call("POST", "/api/events", "demo-analyst", alice, "a1")).status, 202);
  const again = await call("POST", "/api/events", "demo-analyst", alice, "a1");
  assert.equal(again.status, 200);
  assert.equal(again.headers.get("idempotent-replay"), "true");
  assert.equal((await call("POST", "/api/events", "demo-analyst", { ...alice, value: "z@z.example" }, "a1")).status, 422);
});

test("a member cannot report on, or read, another member's account", async () => {
  assert.equal((await call("POST", "/api/events", "demo-alice", bob, "x1")).status, 403);
  await call("POST", "/api/events", "demo-analyst", bob, "b1");
  app.pipeline.tick();
  const mine = (await (await call("GET", "/api/cases", "demo-alice")).json()) as { member_id: string }[];
  assert.ok(mine.length > 0 && mine.every((c) => c.member_id === "alice-ceo"));
  const all = (await (await call("GET", "/api/cases", "demo-analyst")).json()) as unknown[];
  assert.ok(all.length > mine.length);
});

test("operations endpoints are analyst-only and the API never returns raw values", async () => {
  for (const p of ["/api/events", "/api/metrics", "/api/audit"]) assert.equal((await call("GET", p, "demo-bob")).status, 403);
  assert.equal((await call("POST", "/api/faults", "demo-bob", { failNext: 1 })).status, 403);
  const text = await (await call("GET", "/api/events", "demo-analyst")).text();
  assert.ok(!text.includes("alice@acme.example") && !text.includes("9 Elm St"));
});

test("dead-lettered events are listed and can be replayed through the API", async () => {
  await call("POST", "/api/faults", "demo-analyst", { failNext: 4 });
  const r = await call("POST", "/api/events", "demo-analyst", { ...bob, memberId: "carol-coo", value: "7 Pine Rd, Reno, NV" }, "c1");
  const { id } = (await r.json()) as { id: number };
  for (let i = 0; i < 4; i++) {
    app.pipeline.tick();
    now += 10_000;
  }
  assert.equal(((await (await call("GET", "/api/metrics", "demo-analyst")).json()) as { dead: number }).dead, 1);
  assert.equal((await call("POST", `/api/dlq/${id}/replay`, "demo-analyst")).status, 200);
  assert.equal((await call("POST", `/api/dlq/${id}/replay`, "demo-analyst")).status, 409);
});

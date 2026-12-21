import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, beforeEach, test } from "node:test";
import { createApp } from "../src/server.ts";
import { seed } from "../src/db.ts";
import { Bucket } from "../src/http.ts";

let server: Awaited<ReturnType<typeof createApp>>;
let base = "";
const log = console.log;

before(async () => {
  console.log = () => {};
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
beforeEach(async () => {
  await seed(server.db);
});
after(() => {
  console.log = log;
  server.closeAllConnections();
  server.close();
});

async function call(method: string, path: string, opts: { role?: string; body?: unknown; headers?: Record<string, string> } = {}) {
  const r = await fetch(base + path, {
    method,
    headers: { authorization: `Bearer demo-${opts.role ?? "coordinator"}`, "content-type": "application/json", ...opts.headers },
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  });
  return { status: r.status, json: (await r.json()) as any };
}
const when = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10);
const book = (site_id: number, day: string, ref: string, key: string) =>
  call("POST", "/api/visits", { body: { site_id, day, participant_ref: ref }, headers: { "idempotency-key": key } });

test("health, ready and the page need no login", async () => {
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.equal((await fetch(`${base}/ready`)).status, 200);
  const page = await fetch(`${base}/`);
  assert.equal(page.headers.get("x-frame-options"), "DENY");
  assert.match(await page.text(), /Clinical site activation/);
});

test("the API refuses a missing or unknown token", async () => {
  const none = await fetch(`${base}/api/sites`);
  assert.equal(none.status, 401);
  const bad = await fetch(`${base}/api/sites`, { headers: { authorization: "Bearer nope" } });
  assert.equal(bad.status, 401);
});

test("sites page by keyset cursor without gaps or repeats", async () => {
  const seen: number[] = [];
  let cursor: number | null = 0;
  while (cursor !== null) {
    const r: { status: number; json: { items: { id: number }[]; next_cursor: number | null } } = await call("GET", `/api/sites?limit=10&cursor=${cursor}`);
    assert.equal(r.status, 200);
    seen.push(...r.json.items.map((s) => s.id));
    cursor = r.json.next_cursor;
  }
  assert.deepEqual(seen, Array.from({ length: 24 }, (_, i) => i + 1));
  assert.equal((await call("GET", "/api/sites?limit=500")).status, 400);
  assert.equal((await call("GET", "/api/sites?status=bogus")).status, 400);
  assert.ok((await call("GET", "/api/sites?status=training")).json.items.every((s: { status: string }) => s.status === "training"));
});

test("a viewer reads but cannot change anything", async () => {
  assert.equal((await call("GET", "/api/sites/3", { role: "viewer" })).status, 200);
  const r = await call("POST", "/api/sites/3/transition", { role: "viewer", body: { to: "active" }, headers: { "if-match": "1" } });
  assert.equal(r.status, 403);
  assert.equal((await book(1, when(1), "P-1", "viewer-key")).status, 201);
  const v = await call("POST", "/api/visits", { role: "viewer", body: { site_id: 1, day: when(1), participant_ref: "P-2" }, headers: { "idempotency-key": "v2" } });
  assert.equal(v.status, 403);
});

test("activation walks the checklist gates and refuses skipping", async () => {
  const site = (await call("GET", "/api/sites/3")).json;
  assert.equal(site.status, "training");
  const early = await call("POST", "/api/sites/3/transition", { body: { to: "active" }, headers: { "if-match": String(site.version) } });
  assert.equal(early.status, 422);
  assert.equal(early.json.error.code, "checklist_incomplete");
  assert.deepEqual(early.json.error.details.missing, ["staff_trained", "equipment_ready"]);

  let version = site.version;
  for (const item of ["staff_trained", "equipment_ready"]) {
    const r = await call("POST", "/api/sites/3/checklist", { body: { item, done: true }, headers: { "if-match": String(version) } });
    assert.equal(r.status, 200);
    version = r.json.version;
  }
  const ok = await call("POST", "/api/sites/3/transition", { body: { to: "active" }, headers: { "if-match": String(version) } });
  assert.equal(ok.status, 200);
  assert.equal(ok.json.status, "active");

  const skip = await call("POST", "/api/sites/6/transition", { body: { to: "active" }, headers: { "if-match": "1" } });
  assert.equal(skip.status, 422);
  assert.equal(skip.json.error.code, "illegal_transition");
});

test("a stale If-Match is a 409 and a missing one is a 428", async () => {
  const first = await call("POST", "/api/sites/4/checklist", { body: { item: "irb_approved", done: true }, headers: { "if-match": "1" } });
  assert.equal(first.status, 200);
  const stale = await call("POST", "/api/sites/4/checklist", { body: { item: "staff_trained", done: true }, headers: { "if-match": "1" } });
  assert.equal(stale.status, 409);
  assert.equal(stale.json.error.code, "version_conflict");
  assert.equal(stale.json.error.details.current_version, 2);
  const missing = await call("POST", "/api/sites/4/checklist", { body: { item: "staff_trained", done: true } });
  assert.equal(missing.status, 428);
  const checklist = (await call("GET", "/api/sites/4")).json.checklist;
  assert.equal(checklist.staff_trained, false);
});

test("booking: only active sites, idempotent replay, capacity", async () => {
  const day = when(2);
  assert.equal((await book(6, day, "P-1", "k-planned")).json.error.code, "site_not_active");
  const first = await book(1, day, "P-1", "k-1");
  assert.equal(first.status, 201);
  const again = await book(1, day, "P-1", "k-1");
  assert.equal(again.status, 200);
  assert.equal(again.json.replayed, true);
  assert.equal(again.json.visit.id, first.json.visit.id);
  assert.equal((await book(1, day, "P-9", "k-1")).json.error.code, "idempotency_key_reused");

  const cap = (await call("GET", "/api/sites/1")).json.capacity_per_day;
  assert.equal(cap, 2);
  assert.equal((await book(1, day, "P-2", "k-2")).status, 201);
  const full = await book(1, day, "P-3", "k-3");
  assert.equal(full.status, 409);
  assert.equal(full.json.error.code, "day_full");
  const detail = (await call("GET", "/api/sites/1")).json;
  assert.deepEqual(detail.load, [{ day, booked: 2 }]);
});

test("concurrent bookings never exceed capacity", async () => {
  const day = when(3);
  const results = await Promise.all(Array.from({ length: 8 }, (_, i) => book(1, day, `P-${i}`, `race-${i}`)));
  assert.equal(results.filter((r) => r.status === 201).length, 2);
  assert.equal(results.filter((r) => r.status === 409).length, 6);
});

test("booking input is validated", async () => {
  assert.equal((await book(1, "tomorrow", "P-1", "bad-1")).status, 400);
  assert.equal((await book(1, when(-1), "P-1", "bad-2")).status, 400);
  assert.equal((await book(1, when(30), "P-1", "bad-3")).status, 400);
  assert.equal((await book(999, when(1), "P-1", "bad-4")).status, 404);
  const noKey = await call("POST", "/api/visits", { body: { site_id: 1, day: when(1), participant_ref: "P" } });
  assert.equal(noKey.status, 400);
  const huge = await call("POST", "/api/visits", { body: { site_id: 1, day: when(1), participant_ref: "x".repeat(9_000) }, headers: { "idempotency-key": "huge" } });
  assert.equal(huge.status, 413);
});

test("SQL metacharacters in input are data, not code", async () => {
  const r = await book(1, when(1), "P'); drop table sites; --", "inj-1");
  assert.equal(r.status, 201);
  assert.equal((await call("GET", "/api/sites?limit=1")).status, 200);
});

test("ops reports migrations, database and per-route latency; audit records changes", async () => {
  await book(2, when(1), "P-1", "ops-1");
  const ops = (await call("GET", "/api/ops")).json;
  assert.equal(ops.db.ok, true);
  assert.equal(ops.db.migrations_applied.length, ops.db.migrations_known);
  assert.ok(ops.routes.some((r: { route: string }) => r.route === "POST /api/visits"));
  const audit = (await call("GET", "/api/audit")).json.items;
  assert.equal(audit[0].action, "visit.book");
});

test("the rate limit answers 429 once the burst is spent", () => {
  const b = new Bucket(3, 1);
  const t = 1_000_000;
  assert.deepEqual([b.take("a", t), b.take("a", t), b.take("a", t), b.take("a", t)], [true, true, true, false]);
  assert.equal(b.take("a", t + 2_000), true);
  assert.equal(b.take("other", t), true);
});

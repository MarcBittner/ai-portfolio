import assert from "node:assert/strict";
import { test } from "node:test";
import { Demo } from "../src/demo";
import { createApp, streamUrl } from "../src/server";
import { judge, MIN_USERS } from "../src/verdict";

const arm = (users: number, errored: number) => ({ users, errored, used: 0, buyers: 0, p95: null });

test("verdict needs enough users and a difference larger than noise", () => {
  assert.equal(judge(arm(MIN_USERS - 1, 50), arm(1000, 10)).health, "waiting");
  assert.equal(judge(arm(500, 6), arm(500, 5)).health, "healthy");
  assert.equal(judge(arm(500, 45), arm(500, 5)).health, "broken");
  assert.equal(judge(arm(500, 0), arm(500, 40)).health, "healthy");
});

test("the seeded shop has one broken flag, one ignored feature and one healthy one", () => {
  const demo = new Demo();
  demo.reset();
  const r = demo.state().releases;
  assert.equal(r["new-checkout"].health, "broken");
  assert.equal(r["search-suggestions"].health, "healthy");
  assert.ok(r["one-tap-reorder"].arms.on.used / r["one-tap-reorder"].arms.on.users < 0.05);
  demo.setAutoOff(true);
  assert.equal(demo.store.get("new-checkout")?.enabled, false);
  assert.equal(demo.store.get("search-suggestions")?.enabled, true);
});

test("HTTP: a toggle reaches all clients, and bad input is rejected", async () => {
  const demo = new Demo();
  demo.reset();
  const server = createApp(demo, __dirname);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  demo.start(streamUrl(server));
  const base = streamUrl(server).replace("/api/stream", "");
  const post = (path: string, body: string) => fetch(base + path, { method: "POST", body });
  try {
    const end = Date.now() + 5000;
    while (demo.clients.some((c) => c.flags.size === 0) && Date.now() < end) await new Promise((r) => setTimeout(r, 20));
    assert.equal((await post("/api/flags/new-checkout", '{"enabled":false}')).status, 200);
    while (demo.clients.some((c) => c.version !== 1) && Date.now() < end) await new Promise((r) => setTimeout(r, 20));
    assert.equal(demo.state().fleet.current, 40);
    assert.equal(demo.state().fleet.deliveries[0].received, 40);
    assert.equal((await post("/api/flags/new-checkout", '{"percent":500}')).status, 400);
    assert.equal((await post("/api/flags/missing", "{}")).status, 400);
    assert.equal((await post("/api/auto", "nope")).status, 400);
    assert.equal((await fetch(`${base}/api/sql?dialect=oracle`)).status, 400);
    assert.equal((await fetch(`${base}/..%2f..%2fpackage.json`)).status, 404);
    const sql = await (await fetch(`${base}/api/sql?dialect=sqlite`)).json();
    assert.equal(sql.rows.length > 0, true);
  } finally {
    demo.stop();
    server.closeAllConnections();
    server.close();
  }
});

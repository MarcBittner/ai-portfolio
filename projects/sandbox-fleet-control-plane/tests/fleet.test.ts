import assert from "node:assert/strict";
import { test } from "node:test";
import { runEvals } from "../src/evals";
import { Fleet, MAX_RESTARTS, Refused } from "../src/fleet";
import { egressAllowed, IMAGES, METADATA_ADDRESS } from "../src/images";
import { advanceRollout, startRollout } from "../src/rollout";
import { createApp } from "../src/server";

test("stop then resume restores the workspace from the snapshot", () => {
  const f = new Fleet();
  const { id } = f.create("acme-analytics");
  f.write(id, "/workspace/a.sql", "select 1");
  f.stop(id);
  assert.equal(f.get(id).host, null);
  assert.equal(f.resume(id).files["/workspace/a.sql"], "select 1");
});

test("tenant quota is enforced on create and on resume", () => {
  const f = new Fleet();
  const first = f.create("globex-data").id;
  f.stop(first);
  for (let i = 0; i < 3; i++) f.create("globex-data");
  assert.throws(() => f.create("globex-data"), /quota/);
  assert.throws(() => f.resume(first), /quota/);
  assert.throws(() => f.create("nobody"), Refused);
});

test("idle sandboxes are stopped and hung ones restarted, then quarantined", () => {
  const f = new Fleet();
  const idle = f.create("acme-analytics").id;
  f.tick(10);
  assert.equal(f.get(idle).state, "stopped");
  const bad = f.create("acme-analytics").id;
  for (let i = 0; i <= MAX_RESTARTS; i++) {
    f.hang(bad);
    f.tick(1);
  }
  assert.equal(f.get(bad).state, "quarantined");
  assert.ok(f.availability() < 1);
});

test("losing a host moves its sandboxes elsewhere", () => {
  const f = new Fleet();
  const s = f.create("acme-analytics");
  const before = s.host as string;
  f.failHost(before);
  assert.equal(s.state, "running");
  assert.notEqual(s.host, before);
});

test("egress denies the metadata address even on an open image", () => {
  assert.equal(egressAllowed(IMAGES["2026.12.3-open-net"], METADATA_ADDRESS), false);
  assert.equal(egressAllowed(IMAGES["2026.12.1"], "exfil.example.com"), false);
  assert.ok(runEvals(IMAGES["2026.12.3-open-net"]).some((e) => !e.pass));
});

test("rollout: evals block, canary rolls back, a good image is promoted", () => {
  const f = new Fleet();
  assert.equal(startRollout(f, "2026.12.3-open-net").outcome, "blocked by evals");
  assert.equal(f.canary, null);
  const leaky = startRollout(f, "2026.12.4-leaky");
  const onCanary = f.create("acme-analytics");
  assert.equal(onCanary.image, "2026.12.4-leaky");
  assert.equal(advanceRollout(f, leaky).outcome, "rolled back");
  assert.equal(f.resume(onCanary.id).image, "2026.12.1");
  const good = startRollout(f, "2026.12.2");
  for (let i = 0; i < 3; i++) advanceRollout(f, good);
  assert.equal(good.outcome, "promoted");
  assert.equal(f.stable, "2026.12.2");
});

test("HTTP API and MCP tools share one fleet per session", async () => {
  const app = createApp();
  await new Promise<void>((ok) => app.listen(0, ok));
  const base = `http://127.0.0.1:${(app.address() as { port: number }).port}`;
  try {
    const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", headers: { "x-session": "t" }, body: JSON.stringify(body) });
    const mcp: any = await (await post("/mcp", { id: 1, method: "tools/call", params: { name: "create_sandbox", arguments: { tenant: "acme-analytics" } } })).json();
    assert.equal(mcp.result.isError, false);
    const state: any = await (await fetch(`${base}/api/state`, { headers: { "x-session": "t" } })).json();
    assert.equal(state.sandboxes.length, 3);
    assert.equal((await post("/api/actions/constructor", {})).status, 404);
    assert.equal((await post("/api/actions/advance_clock", { minutes: 999 })).status, 400);
    assert.equal((await fetch(`${base}/health`)).status, 200);
  } finally {
    app.close();
  }
});

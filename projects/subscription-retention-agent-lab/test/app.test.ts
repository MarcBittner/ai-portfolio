import { test } from "node:test";
import assert from "node:assert/strict";
import { runAgent, zTest } from "../src/agent.ts";
import { makeSubscribers } from "../src/data.ts";
import { BAD_DRAFT, check, template } from "../src/message.ts";
import { createApp } from "../src/server.ts";

test("same seed gives the same run", () => {
  assert.deepEqual(runAgent(7, 400), runAgent(7, 400));
});

test("agent ships useful tactics and rejects ones that do not beat the holdout", () => {
  const r = runAgent(7, 5000);
  assert.ok(r.shipped >= 1, "at least one tactic ships");
  for (const c of r.cells) {
    if (c.decision === "ship") assert.ok(c.z >= 1.64 && c.netUsdPerSubscriber > 0);
  }
  assert.ok(r.cells.some((c) => c.decision === "reject"), "something is rejected");
});

test("a zero budget ships nothing", () => {
  assert.equal(runAgent(7, 0).shipped, 0);
});

test("z test sees a real difference and ignores a tie", () => {
  assert.ok(zTest(70, 100, 50, 100) > 2);
  assert.equal(zTest(50, 100, 50, 100), 0);
});

test("planted bad message is blocked, template passes", () => {
  const s = makeSubscribers(50, 3)[0];
  assert.ok(check(BAD_DRAFT, s, "skip_next").length >= 2);
  assert.deepEqual(check(template(s, "discount_10"), s, "discount_10"), []);
  assert.deepEqual(check(template(s, "skip_next"), s, "skip_next"), []);
});

test("server answers health, run and a blocked message", async () => {
  const srv = createApp().listen(0);
  const port = (srv.address() as any).port;
  const base = `http://127.0.0.1:${port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const top = await (await fetch(`${base}/api/subscribers?seed=7`)).json();
    assert.equal(top.length, 8);
    const run = await (await fetch(`${base}/api/run`, { method: "POST", body: "{}" })).json();
    assert.ok(run.cells.length >= 3);
    const m = await (await fetch(`${base}/api/message`, { method: "POST", body: JSON.stringify({ id: top[0].id, mode: "bad" }) })).json();
    assert.ok(m.rejected.reasons.length > 0);
  } finally {
    srv.close();
  }
});

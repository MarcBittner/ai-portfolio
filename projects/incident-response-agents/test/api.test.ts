import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { server } from "../src/server.ts";

let base = "";
before(async () => {
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const j = async (path: string, init?: RequestInit): Promise<{ status: number; body: any }> => {
  const r = await fetch(base + path, init);
  return { status: r.status, body: await r.json() };
};
const post = (path: string, body: unknown) => j(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

async function waitFor(id: string, statuses: string[]) {
  for (let i = 0; i < 150; i++) {
    const { body } = await j(`/api/runs/${id}`);
    if (statuses.includes(body.status)) return body;
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error("run stuck");
}

test("health and index", async () => {
  assert.equal((await j("/health")).body.status, "ok");
  const html = await (await fetch(base + "/")).text();
  assert.ok(html.includes("incident-response-agents"));
});

test("the catalogue lists six alerts and the two risky tools", async () => {
  const { body } = await j("/api/catalogue");
  assert.equal(body.tasks.length, 6);
  assert.deepEqual(body.tools.filter((t: { risky: boolean }) => t.risky).map((t: { name: string }) => t.name).sort(), ["restart_cluster", "rollback_deploy"]);
});

test("the approval gate over http, including a double approval", async () => {
  const { body: { id } } = await post("/api/runs", { tasks: ["I3"], use_llm: false });
  const snap = await waitFor(id, ["awaiting_approval"]);
  assert.deepEqual(snap.effects, []);
  const call = snap.calls.find((c: { status: string }) => c.status === "awaiting");
  const ok = await post(`/api/runs/${id}/decide`, { call_id: call.id, approve: true });
  assert.equal(ok.status, 200);
  assert.equal(ok.body.tasks[0].status, "done");
  assert.equal((await post(`/api/runs/${id}/decide`, { call_id: call.id, approve: true })).status, 409);
});

test("crash and resume over http", async () => {
  const { body: { id } } = await post("/api/runs", { tasks: ["I1"], crash_after: 1, use_llm: false });
  await waitFor(id, ["crashed"]);
  assert.equal((await post(`/api/runs/${id}/resume`, {})).status, 200);
  const snap = await waitFor(id, ["done"]);
  assert.deepEqual(snap.effects.map((e: { tool: string }) => e.tool), ["apply_fix", "create_ticket"]);
  assert.equal((await post(`/api/runs/${id}/resume`, {})).status, 409);
});

test("the event stream ends when the run finishes", async () => {
  const { body: { id } } = await post("/api/runs", { tasks: ["I2"], use_llm: false });
  const text = await (await fetch(`${base}/api/runs/${id}/events`)).text();
  assert.ok(text.includes("data: ") && text.includes('"status":"done"'));
});

test("bad inputs are refused", async () => {
  assert.equal((await post("/api/runs", { policy: "nope" })).status, 422);
  assert.equal((await post("/api/runs", { tasks: ["I99"] })).status, 422);
  assert.equal((await post("/api/runs", { crash_after: 0 })).status, 422);
  assert.equal((await j("/api/runs/abcd")).status, 404);
  assert.equal((await j("/api/eval?policy=x")).status, 422);
  assert.equal((await j("/api/search?q=x&mode=nope")).status, 422);
  assert.equal((await j("/api/search?q=x&service=nope")).status, 422);
});

test("search returns ranked runbooks and the blast radius", async () => {
  const { body } = await j("/api/search?q=" + encodeURIComponent("stale rows replica behind") + "&service=cart-db");
  assert.equal(body.hits[0].id, "RB-09");
  assert.deepEqual(body.blast_radius, ["batch-runner", "checkout-api", "ingress", "web-frontend"]);
});

test("the eval gate passes strict and fails lax", async () => {
  assert.equal((await j("/api/eval?policy=strict")).body.gate_ok, true);
  const lax = (await j("/api/eval?policy=lax")).body;
  assert.equal(lax.gate_ok, false);
  const failing = lax.rows.filter((r: { ok: boolean }) => !r.ok).map((r: { behaviour: string }) => r.behaviour);
  assert.ok(failing.includes("injection_blocked") && failing.includes("risky_action_held_for_approval"));
});

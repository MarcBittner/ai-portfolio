import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app.js";
import { GatewayUnavailable, type Gateway } from "../src/llm.js";

const gw = (text: string | Error): Gateway => ({
  chat: async () => {
    if (text instanceof Error) throw text;
    return { text, tier: "fallback", label: "Qwen" };
  },
});
const call = (app: ReturnType<typeof createApp>, m: string, p: string, j: unknown = null, v = "v") => app.handle(m, p, j, v);

test("health, queue and scenario", async () => {
  const app = createApp(null);
  assert.equal((await call(app, "GET", "/health")).status, 200);
  const q: any = (await call(app, "GET", "/api/queue")).body;
  assert.equal(q.rows.length, 90);
  assert.ok((await call(app, "GET", "/api/scenario")).body);
});

test("unknown artifact and route are 404", async () => {
  const app = createApp(null);
  assert.equal((await call(app, "GET", "/api/artifact/A999")).status, 404);
  assert.equal((await call(app, "GET", "/api/nothing")).status, 404);
});

test("faculty decision moves the report for that visitor only", async () => {
  const app = createApp(null);
  const q: any = (await call(app, "GET", "/api/queue")).body;
  const pending = q.rows.find((r: any) => r.route === "faculty");
  const before: any = (await call(app, "GET", "/api/report", null, "a")).body;
  const o = before.rows.find((r: any) => r.outcome === pending.outcome);
  assert.equal((await call(app, "POST", `/api/artifact/${pending.id}/decide`, { level: 4 }, "a")).status, 200);
  const after: any = (await call(app, "GET", "/api/report", null, "a")).body;
  const o2 = after.rows.find((r: any) => r.outcome === pending.outcome);
  assert.equal(o2.all.pending, o.all.pending - 1);
  const other: any = (await call(app, "GET", "/api/report", null, "b")).body;
  assert.equal(other.rows.find((r: any) => r.outcome === pending.outcome).all.pending, o.all.pending);
});

test("decision level is validated", async () => {
  const app = createApp(null);
  assert.equal((await call(app, "POST", "/api/artifact/A001/decide", { level: 9 })).status, 400);
  assert.equal((await call(app, "POST", "/api/artifact/A001/decide", {})).status, 400);
});

test("reword without a gateway falls back to the code wording", async () => {
  const app = createApp(null);
  const r: any = (await call(app, "POST", "/api/artifact/A001/reword", {})).body;
  assert.equal(r.used, false);
  assert.ok(r.text);
});

test("reword accepts a faithful model sentence and rejects an invented number", async () => {
  const ok: any = (await call(createApp(gw("Developing work with some evidence.")), "POST", "/api/artifact/A001/reword", {})).body;
  assert.equal(ok.used, true);
  const bad: any = (await call(createApp(gw("Nine in ten students at this level pass, 93%.")), "POST", "/api/artifact/A001/reword", {})).body;
  assert.equal(bad.used, false);
  assert.match(bad.reason, /not computed/);
});

test("reword survives a gateway failure", async () => {
  const r: any = (await call(createApp(gw(new GatewayUnavailable("gateway HTTP 429"))), "POST", "/api/artifact/A001/reword", {})).body;
  assert.equal(r.used, false);
  assert.match(r.reason, /429/);
});

test("eval endpoint returns one row per outcome with a rule", async () => {
  const b: any = (await call(createApp(null), "GET", "/api/eval")).body;
  assert.equal(b.rows.length, 3);
  assert.equal(b.threshold.exact, 0.9);
});

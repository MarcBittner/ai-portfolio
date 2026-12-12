import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app.js";
import { GatewayUnavailable, parseObject, type Gateway } from "../src/llm.js";

const gw = (text: string | Error): Gateway => ({
  url: "x",
  timeoutMs: 1,
  chat: async () => {
    if (text instanceof Error) throw text;
    return { text, tier: "fallback", label: "Qwen" };
  },
});
const call = (app: ReturnType<typeof createApp>, m: string, p: string, j: unknown = null) => app.handle(m, p, j, "v");

test("health and team", async () => {
  const app = createApp(null);
  assert.equal((await call(app, "GET", "/health")).status, 200);
  const t: any = (await call(app, "GET", "/api/team")).body;
  assert.equal(t.rows.length, 7);
  assert.equal(t.total.engineers_abstained, 2);
});

test("detail and 404", async () => {
  const app = createApp(null);
  assert.equal((await call(app, "GET", "/api/engineer/priya")).status, 200);
  assert.equal((await call(app, "GET", "/api/engineer/nobody")).status, 404);
});

test("model brief without a gateway is the rules brief", async () => {
  const r: any = (await call(createApp(null), "POST", "/api/engineer/priya/brief", { model: true })).body;
  assert.equal(r.source, "rules");
  assert.match(r.note, /unavailable/);
});

test("too little never calls the model", async () => {
  const app = createApp(gw(new Error("model called")));
  const r: any = (await call(app, "POST", "/api/engineer/theo/brief", { model: true })).body;
  assert.equal(r.source, "rules");
  assert.equal((await call(app, "GET", "/api/engineer/theo/attacks")).status, 409);
});

for (const reply of ['{"strength":"Saves 99% with the agent.","growth":"x","ask":"y"}', "not json"]) {
  test(`bad model reply falls back: ${reply.slice(0, 12)}`, async () => {
    const r: any = (await call(createApp(gw(reply)), "POST", "/api/engineer/priya/brief", { model: true })).body;
    assert.equal(r.source, "rules");
    assert.ok(r.brief.strength);
  });
}

test("gateway error falls back with the reason", async () => {
  const r: any = (await call(createApp(gw(new GatewayUnavailable("gateway HTTP 429"))), "POST", "/api/engineer/priya/brief", { model: true })).body;
  assert.equal(r.source, "rules");
  assert.match(r.note, /429/);
});

test("good model reply is labelled", async () => {
  const plain: any = (await call(createApp(null), "GET", "/api/engineer/priya")).body;
  const { strength, growth, ask } = plain.brief;
  const r: any = (await call(createApp(gw(JSON.stringify({ strength, growth, ask }))), "POST", "/api/engineer/priya/brief", { model: true })).body;
  assert.equal(r.source, "model");
  assert.equal(r.tier, "fallback");
  assert.equal(r.label, "Qwen");
});

test("eval endpoint passes", async () => {
  assert.equal(((await call(createApp(null), "GET", "/api/eval")).body as any).pass, true);
});

test("parseObject finds the object in chatter", () => {
  assert.deepEqual(parseObject('Sure! {"a": 1} done'), { a: 1 });
  assert.equal(parseObject("none"), null);
});

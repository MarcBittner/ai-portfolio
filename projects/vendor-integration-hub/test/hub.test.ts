import assert from "node:assert/strict";
import { test } from "node:test";
import { handle } from "../src/api.ts";
import { isVerification } from "../src/contracts.ts";
import { Engine, statusOf } from "../src/engine.ts";
import { buildServer } from "../src/server.ts";
import { KINDS, type Subject } from "../src/types.ts";
import { VendorFleet } from "../src/vendors.ts";
import { ApiError, VerificationClient } from "../sdk/client.ts";

const FAST = { backoffBaseMs: 2, backoffCapMs: 10 };
const biz: Subject = { name: "Acme Freight LLC", country: "US", type: "business" };

function engine(extra: ConstructorParameters<typeof Engine>[0] = {}) {
  return new Engine({ bus: FAST, fleet: new VendorFleet(1), ...extra });
}

async function until(cond: () => boolean, ms = 3000) {
  const end = Date.now() + ms;
  while (!cond()) {
    if (Date.now() > end) assert.fail("condition not reached");
    await new Promise((r) => setTimeout(r, 3));
  }
}

const post = (e: Engine, key: string, body: unknown, headers: Record<string, string> = {}, v = 2) =>
  handle(e, { method: "POST", path: `/api/v${v}/checks`, headers: { authorization: `Bearer ${key}`, ...headers }, body });

test("every vendor adapter emits the internal contract for every sample subject", async () => {
  const fleet = new VendorFleet(0);
  const subjects: Subject[] = [biz, { name: "Northwind Holdings", country: "GB", type: "business" }, { name: "Viktor Petrov", country: "CY", type: "person" }, { name: "Kestrel Imports", country: "US", type: "business" }];
  for (const s of subjects) for (const k of KINDS) assert.ok(isVerification(await fleet.call(k, s)), `${k} ${s.name}`);
});

test("v1 and v2 serve one result with different shapes; v1 is flagged deprecated", async () => {
  const e = engine();
  const r2 = post(e, "demo-key-pro", { subject: biz, kinds: ["aml"] }, {}, 2);
  const r1 = post(e, "demo-key-pro", { subject: biz, kinds: ["aml"] }, {}, 1);
  await until(() => statusOf(e.checks.get((r1.body as { id: string }).id)!) === "completed" && statusOf(e.checks.get((r2.body as { id: string }).id)!) === "completed");
  const g1 = handle(e, { method: "GET", path: `/api/v1/checks/${(r1.body as { id: string }).id}`, headers: { authorization: "Bearer demo-key-pro" }, body: {} });
  const g2 = handle(e, { method: "GET", path: `/api/v2/checks/${(r2.body as { id: string }).id}`, headers: { authorization: "Bearer demo-key-pro" }, body: {} });
  const a = (g1.body as { results: { aml: Record<string, unknown> } }).results.aml;
  const b = (g2.body as { results: { aml: Record<string, unknown> } }).results.aml;
  assert.equal(a.contract, "verification.v1");
  assert.equal("band" in a, false);
  assert.equal(b.contract, "verification.v2");
  assert.equal(b.band, "low");
  assert.equal(g1.headers["deprecation"], "true");
  assert.equal(g2.headers["deprecation"], undefined);
  e.stop();
});

test("auth: no key is 401, a bad body is 400 problem+json", () => {
  const e = engine();
  assert.equal(post(e, "nope", { subject: biz }).status, 401);
  const bad = post(e, "demo-key-pro", { subject: { name: "", country: "usa", type: "x" } });
  assert.equal(bad.status, 400);
  assert.equal(bad.headers["content-type"], "application/problem+json");
  e.stop();
});

test("rate limit: the free key gets 429 with Retry-After after its burst, and refills with time", () => {
  let t = 1_000_000;
  const e = engine({ now: () => t });
  const codes = Array.from({ length: 7 }, () => post(e, "demo-key-free", { subject: biz, kinds: ["kyb"] }).status);
  assert.deepEqual(codes, [202, 202, 202, 202, 202, 429, 429]);
  const denied = post(e, "demo-key-free", { subject: biz, kinds: ["kyb"] });
  assert.equal(denied.headers["retry-after"], "1");
  t += 1100;
  assert.equal(post(e, "demo-key-free", { subject: biz, kinds: ["kyb"] }).status, 202);
  e.stop();
});

test("idempotency: the same key returns the same check and creates no second one", () => {
  const e = engine();
  const h = { "idempotency-key": "order-42" };
  const a = post(e, "demo-key-pro", { subject: biz, kinds: ["kyb"] }, h);
  const b = post(e, "demo-key-pro", { subject: biz, kinds: ["kyb"] }, h);
  assert.equal(a.status, 202);
  assert.equal(b.status, 200);
  assert.equal(b.headers["idempotent-replay"], "true");
  assert.equal((b.body as { id: string }).id, (a.body as { id: string }).id);
  assert.equal(e.checks.size, 1);
  e.stop();
});

test("a down vendor retries with backoff, dead-letters, and replay completes once it recovers", async () => {
  const e = engine();
  e.fleet.setMode("sanctions-screen", "down");
  const id = (post(e, "demo-key-pro", { subject: biz, kinds: ["aml", "kyb"] }).body as { id: string }).id;
  await until(() => e.bus.dlq.length === 1);
  const dl = e.bus.dlq[0]!;
  assert.equal(dl.rec.attempt, 3);
  assert.ok(e.bus.events.some((ev) => ev.type === "retry"));
  assert.equal(statusOf(e.checks.get(id)!), "needs_attention");
  assert.ok(e.checks.get(id)!.results.kyb, "the healthy vendor was not held back");
  e.fleet.setMode("sanctions-screen", "ok");
  assert.ok(e.replay(dl.id));
  await until(() => statusOf(e.checks.get(id)!) === "completed");
  assert.equal(e.bus.dlq.length, 0);
  e.stop();
});

test("a permanent vendor error is dead-lettered on the first attempt with no retry", async () => {
  const e = engine();
  post(e, "demo-key-pro", { subject: { name: "Poison Pill Ltd", country: "ZZ", type: "business" }, kinds: ["kyb"] });
  await until(() => e.bus.dlq.length === 1);
  assert.equal(e.bus.dlq[0]!.permanent, true);
  assert.equal(e.bus.dlq[0]!.rec.attempt, 0);
  assert.equal(e.bus.events.filter((ev) => ev.type === "retry").length, 0);
  e.stop();
});

test("the circuit breaker opens after 5 failures and later jobs skip the vendor", async () => {
  const e = engine({ breakerCoolMs: 60_000, bus: { ...FAST, maxAttempts: 2 } });
  e.fleet.setMode("registry-lookup", "down");
  for (let i = 0; i < 6; i++) post(e, "demo-key-pro", { subject: biz, kinds: ["kyb"] }, { "idempotency-key": `k${i}` });
  await until(() => e.breakers.get("registry-lookup")!.state === "open");
  const before = e.fleet.state.get("registry-lookup")!.calls;
  post(e, "demo-key-pro", { subject: biz, kinds: ["kyb"] }, { "idempotency-key": "after" });
  await until(() => e.bus.lag === 0 || e.bus.dlq.length >= 7, 4000);
  assert.equal(e.fleet.state.get("registry-lookup")!.calls, before);
  e.stop();
});

test("backpressure: at the high watermark new work is refused with 503 and Retry-After, none is lost", async () => {
  const e = new Engine({ bus: { ...FAST, highWatermark: 10 }, fleet: new VendorFleet(30) });
  const codes: number[] = [];
  for (let i = 0; i < 8; i++) codes.push(post(e, "demo-key-pro", { subject: biz, kinds: ["kyb", "aml"] }, { "idempotency-key": `b${i}` }).status);
  assert.equal(codes.filter((c) => c === 202).length, 5);
  assert.equal(codes.filter((c) => c === 503).length, 3);
  const refused = post(e, "demo-key-pro", { subject: biz, kinds: ["kyb", "aml"] }, { "idempotency-key": "z" });
  assert.equal(refused.headers["retry-after"], "1");
  assert.equal(e.checks.size, 5);
  await until(() => e.bus.lag === 0, 5000);
  assert.ok([...e.checks.values()].every((c) => statusOf(c) === "completed"));
  e.stop();
});

test("SDK honours Retry-After on 429 and succeeds; a 400 raises ApiError", async () => {
  let t = 5_000_000;
  const e = engine({ now: () => t });
  const server = buildServer(e).listen(0);
  await new Promise((r) => server.once("listening", r));
  const port = (server.address() as { port: number }).port;
  try {
    const c = new VerificationClient({ baseUrl: `http://127.0.0.1:${port}`, apiKey: "demo-key-free", sleep: async (ms) => void (t += ms) });
    for (let i = 0; i < 5; i++) await c.createCheck(biz, ["kyb"]);
    const sixth = await c.createCheck(biz, ["kyb"]);
    assert.ok(sixth.id);
    assert.deepEqual(c.retries.map((r) => r.status), [429]);
    await assert.rejects(c.createCheck({ ...biz, country: "usa" }), (err: unknown) => err instanceof ApiError && err.status === 400);
  } finally {
    server.close();
    e.stop();
  }
});

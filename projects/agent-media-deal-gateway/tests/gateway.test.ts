import test from "node:test";
import assert from "node:assert/strict";
import { ApiError, Gateway, KEYS } from "../src/core.js";
import { App } from "../src/app.js";

const agent = KEYS["demo-agent-key"];
const deal = (impressions = 1000, bid = 5_000_000) => ({ placementId: "pl_news_home_300x250", impressions, bidCpmMicros: bid });

test("same idempotency key and body replays the same deal and books once", () => {
  const gw = new Gateway();
  const a = gw.createDeal(agent, "k1", deal());
  const b = gw.createDeal(agent, "k1", deal());
  assert.equal(b.replay, true);
  assert.equal(a.value.id, b.value.id);
  assert.equal(gw.inventory.get("pl_news_home_300x250")!.available, 2_000_000 - 1000);
});

test("same key with a different body is refused", () => {
  const gw = new Gateway();
  gw.createDeal(agent, "k1", deal());
  assert.throws(() => gw.createDeal(agent, "k1", deal(2000)), (e: ApiError) => e.code === "idempotency_key_reused");
});

test("a burst never oversells inventory", () => {
  const gw = new Gateway();
  const r = gw.burstRun(agent, 5000, "pl_podcast_midroll", 100);
  assert.equal(r.booked, 2500);
  assert.equal(r.rejected, 2500);
  assert.equal(gw.inventory.get("pl_podcast_midroll")!.available, 0);
});

test("bid below floor is rejected and emits an event", () => {
  const gw = new Gateway();
  assert.throws(() => gw.createDeal(agent, "k", deal(1000, 1_000_000)), (e: ApiError) => e.code === "below_floor");
  assert.equal(gw.events.at(-1)!.type, "deal.rejected");
});

test("read-only key cannot transact; missing key is 401", () => {
  const gw = new Gateway();
  assert.throws(() => gw.authenticate("Bearer demo-readonly-key", "transact"), (e: ApiError) => e.status === 403);
  assert.throws(() => gw.authenticate(undefined, "read"), (e: ApiError) => e.status === 401);
});

test("rate limit returns 429 with Retry-After, then recovers with time", () => {
  let t = 0;
  const gw = new Gateway(10, 3, () => t);
  for (let i = 0; i < 3; i++) gw.authenticate("Bearer demo-agent-key", "read");
  assert.throws(() => gw.authenticate("Bearer demo-agent-key", "read"), (e: ApiError) => e.status === 429 && "Retry-After" in e.headers);
  t = 1000;
  gw.authenticate("Bearer demo-agent-key", "read");
});

test("v1 and v2 expose the same deal in different shapes; v1 is marked deprecated", () => {
  const app = new App(new Gateway());
  const h = { authorization: "Bearer demo-human-key", "idempotency-key": "x" };
  const r1 = app.rest("POST", "/v1/deals", new URLSearchParams(), h, { placement: "pl_news_home_300x250", impressions: 1000, bid_cpm: 5 });
  assert.equal((r1.body as any).bid_cpm, 5);
  assert.equal(r1.headers!.Deprecation, "true");
  const r2 = app.rest("POST", "/v2/deals", new URLSearchParams(), { ...h, "idempotency-key": "y" }, { placementId: "pl_news_home_300x250", impressions: 1000, bidCpm: { amountMicros: 5_000_000, currency: "USD" } });
  assert.equal((r2.body as any).bidCpm.amountMicros, 5_000_000);
  assert.equal(r2.headers!.Deprecation, undefined);
});

test("MCP create_deal and A2A book share one idempotency ledger", () => {
  const app = new App(new Gateway());
  const args = { idempotencyKey: "same", ...deal() };
  const m: any = app.mcp("Bearer demo-agent-key", { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "create_deal", arguments: args } });
  const first = JSON.parse(m.result.content[0].text);
  const a: any = app.a2a("Bearer demo-agent-key", { jsonrpc: "2.0", id: 2, method: "message/send", params: { message: { parts: [{ kind: "data", data: { skill: "book", ...args } }] } } });
  const second = a.result.artifacts[0].parts[0].data;
  assert.equal(second.replay, true);
  assert.equal(second.id, first.id);
});

test("A2A negotiation: accept, counter within 10 percent, reject far below", () => {
  const gw = new Gateway();
  assert.equal(gw.negotiate(agent, "pl_news_home_300x250", 1000, 4_200_000).outcome, "accept");
  assert.equal(gw.negotiate(agent, "pl_news_home_300x250", 1000, 3_900_000).outcome, "counter");
  assert.equal(gw.negotiate(agent, "pl_news_home_300x250", 1000, 2_000_000).outcome, "reject");
});

test("events can be resumed after a sequence number", () => {
  const gw = new Gateway();
  gw.createDeal(agent, "a", deal());
  const seq = gw.events.at(-1)!.seq;
  gw.createDeal(agent, "b", deal());
  assert.deepEqual(gw.eventsAfter(seq).map((e) => e.type), ["deal.created"]);
});

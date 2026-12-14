import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

async function boot() {
  const server = createApp();
  await new Promise<void>((r) => server.listen(0, r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const call = async (method: string, path: string, body?: unknown, headers: Record<string, string> = {}) => {
    const r = await fetch(base + path, { method, headers: { "content-type": "application/json", ...headers }, body: body ? JSON.stringify(body) : undefined });
    return { status: r.status, body: (await r.json()) as any };
  };
  return { call, close: () => server.close() };
}

const good = { name: "Spring Run", venue: "Playhouse Main Stage", eventDate: "2027-04-10", onSale: "2027-01-05", feePct: 10, refund: "Full refund until 7 days before.", tiers: [{ name: "Stalls", price: 70, qty: 400 }] };

test("health and seeded state", async () => {
  const { call, close } = await boot();
  assert.equal((await call("GET", "/health")).status, 200);
  const s = await call("GET", "/api/state");
  assert.equal(s.body.events.length, 2);
  assert.equal(s.body.events[0].state, "on_sale");
  close();
});

test("publishing a config with a missing refund policy is refused with the rule named", async () => {
  const { call, close } = await boot();
  const r = await call("POST", "/api/events/2/transition", { to: "configured" });
  assert.equal(r.status, 422);
  assert.ok(r.body.issues.some((i: any) => i.rule === "refund-required"));
  close();
});

test("capacity and venue double booking are rules", async () => {
  const { call, close } = await boot();
  const over = await call("POST", "/api/events", { sponsor: "X", config: { ...good, tiers: [{ name: "All", price: 10, qty: 700 }] } });
  assert.ok(over.body.draftIssues.some((i: any) => i.rule === "capacity"));
  const clash = await call("POST", "/api/events", { sponsor: "X", config: { ...good, venue: "Harbor Amphitheatre", eventDate: "2027-07-17" } });
  assert.ok(clash.body.draftIssues.some((i: any) => i.rule === "venue-double-booked"));
  close();
});

test("draft to on sale, then stale save gets 409", async () => {
  const { call, close } = await boot();
  const c = await call("POST", "/api/events", { sponsor: "Playhouse", config: good });
  const id = c.body.event.id;
  assert.equal(c.body.draftIssues.length, 0);
  assert.equal((await call("POST", `/api/events/${id}/transition`, { to: "configured" })).body.state, "configured");
  assert.equal((await call("POST", `/api/events/${id}/transition`, { to: "on_sale" })).body.state, "on_sale");
  const a = await call("PUT", `/api/events/${id}`, { config: { ...good, name: "Spring Run II" } }, { "if-match": "1" });
  assert.equal(a.status, 200);
  assert.equal(a.body.version, 2);
  const b = await call("PUT", `/api/events/${id}`, { config: { ...good, feePct: 11 } }, { "if-match": "1" });
  assert.equal(b.status, 409);
  close();
});

test("live changes: quantity below sold refused, big price move needs a second person", async () => {
  const { call, close } = await boot();
  const base = (await call("GET", "/api/events/1")).body.config;
  const low = await call("PUT", "/api/events/1", { config: { ...base, tiers: [{ name: "General", price: 85, qty: 300 }, base.tiers[1]] } }, { "if-match": "1" });
  assert.equal(low.status, 422);
  assert.ok(low.body.issues.some((i: any) => i.rule === "qty-below-sold"));
  const jump = { ...base, tiers: [{ name: "General", price: 120, qty: 800 }, base.tiers[1]] };
  const no = await call("PUT", "/api/events/1", { config: jump }, { "if-match": "1" });
  assert.ok(no.body.issues.some((i: any) => i.rule === "price-jump"));
  const self = await call("PUT", "/api/events/1", { config: jump, approvedBy: "sponsor-user" }, { "if-match": "1" });
  assert.equal(self.status, 422);
  const ok = await call("PUT", "/api/events/1", { config: jump, approvedBy: "ops-lead" }, { "if-match": "1" });
  assert.equal(ok.status, 200);
  assert.ok(ok.body.history[1].changes.some((c: string) => c.includes("price")));
  close();
});

test("sales are idempotent and capped; cancelling with sales is refused", async () => {
  const { call, close } = await boot();
  const k = { "idempotency-key": "abc" };
  const one = await call("POST", "/api/events/1/sell", { tier: "VIP", qty: 5 }, k);
  const two = await call("POST", "/api/events/1/sell", { tier: "VIP", qty: 5 }, k);
  assert.equal(one.body.replay, false);
  assert.equal(two.body.replay, true);
  assert.equal(two.body.sold.VIP, 45);
  assert.equal((await call("POST", "/api/events/1/sell", { tier: "VIP", qty: 500 }, { "idempotency-key": "z" })).status, 409);
  assert.equal((await call("POST", "/api/events/1/transition", { to: "cancelled" })).status, 409);
  close();
});

test("ops: audit chain, counters and alerts reflect what happened", async () => {
  const { call, close } = await boot();
  const base = (await call("GET", "/api/events/1")).body.config;
  for (let i = 0; i < 3; i++) await call("PUT", "/api/events/1", { config: base }, { "if-match": "9" });
  const ops = (await call("GET", "/api/ops")).body;
  assert.equal(ops.counters.conflicts, 3);
  assert.equal(ops.alerts.find((a: any) => a.name === "edit-contention").firing, true);
  assert.ok(ops.logs.some((l: any) => l.msg === "stale edit"));
  close();
});

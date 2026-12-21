import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp, DEMO_KEYS } from "../src/app.ts";
import { authorize, signToken, verifyToken } from "../src/auth.ts";
import { ReadThroughCache } from "../src/cache.ts";
import { runConformance } from "../src/conformance.ts";
import { RateLimiter, SharedStore, simulateFleet } from "../src/limiter.ts";
import { budgetReport, budgetSeconds, burnRate, pageNow } from "../src/slo.ts";

test("sliding window blocks the call after the limit and recovers in the next window", () => {
  let t = 0;
  const l = new RateLimiter(new SharedStore(), () => t, "n1");
  const r = Array.from({ length: 4 }, () => l.check("k", 3).allowed);
  assert.deepEqual(r, [true, true, true, false]);
  t = 2500;
  assert.equal(l.check("k", 3).allowed, true);
});

test("per-server counters overshoot a fleet limit; a shared counter does not", () => {
  const per = simulateFleet({ nodes: 4, offered: 300, limit: 100, mode: "per-node" });
  const shared = simulateFleet({ nodes: 4, offered: 300, limit: 100, mode: "shared" });
  assert.equal(per.allowed, 300);
  assert.equal(per.overshootPct, 200);
  assert.equal(shared.allowed, 100);
});

test("IAM: explicit deny beats allow, default is deny", () => {
  const p = [
    { effect: "allow" as const, actions: ["geocode:*"], resources: ["places/*"] },
    { effect: "deny" as const, actions: ["geocode:*"], resources: ["places/restricted-*"] },
  ];
  assert.equal(authorize(p, "geocode:read", "places/nyc").allowed, true);
  assert.equal(authorize(p, "geocode:read", "places/restricted-1").allowed, false);
  assert.equal(authorize(p, "billing:read", "places/nyc").allowed, false);
});

test("token: tamper and expiry are rejected", () => {
  const t = signToken("s", { sub: "a", tenant: "t", exp: 100 });
  assert.equal(verifyToken("s", t, 50).ok, true);
  assert.equal(verifyToken("s", t, 100).ok, false);
  assert.equal(verifyToken("other", t, 50).ok, false);
  assert.equal(verifyToken("s", t.replace(/^./, "x"), 50).ok, false);
});

test("cache: concurrent misses collapse to one load; stale answer served while refreshing", async () => {
  let now = 0;
  let loads = 0;
  const c = new ReadThroughCache<number>(() => now, 100, 1000);
  const load = async () => ++loads;
  await Promise.all([c.get("a", load), c.get("a", load), c.get("a", load)]);
  assert.equal(loads, 1);
  now = 500;
  const r = await c.get("a", load);
  assert.equal(r.source, "stale");
  assert.equal(r.value, 1);
});

test("error budget: 99.99% is 259.2 s a month and burn rate is relative to it", () => {
  assert.equal(budgetSeconds(), 259.2);
  const r = budgetReport([{ name: "x", minutes: 5, severity: 1 }]);
  assert.equal(r.burnedSec, 300);
  assert.equal(r.verdict, "exhausted");
  assert.equal(burnRate(0.0014), 14);
  assert.equal(pageNow(0.002, 0.0016), true);
  assert.equal(pageNow(0.002, 0.0001), false);
});

test("conformance suite passes on the shipped chain", async () => {
  const checks = await runConformance(() => createApp({ clock: () => Date.now(), upstreamMs: 1 }), { free: DEMO_KEYS[0]!.key, pro: DEMO_KEYS[1]!.key });
  assert.deepEqual(checks.filter((c) => !c.pass), []);
});

test("conformance suite fails when a key it depends on is not valid", async () => {
  const checks = await runConformance(() => createApp({ clock: () => Date.now(), upstreamMs: 1 }), { free: DEMO_KEYS[0]!.key, pro: "not-a-key" });
  assert.ok(checks.some((c) => !c.pass));
});

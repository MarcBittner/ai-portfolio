import assert from "node:assert/strict";
import { test } from "node:test";
import { authenticate, demoKeys } from "../src/auth.ts";
import { allowedDowntimeSeconds, burn } from "../src/budget.ts";
import { GlobalLimiter } from "../src/limiter.ts";
import { cacheScenario, limitScenario, outageScenario, rng } from "../src/sim.ts";
import { SharedStore } from "../src/store.ts";

test("99.99% over 30 days allows 259.2 seconds", () => {
  assert.equal(allowedDowntimeSeconds(99.99), 259.2);
  assert.equal(allowedDowntimeSeconds(99.9), 2592);
});

test("burn: failures at exactly the budget consume 100%", () => {
  const b = burn({ targetPct: 99.99, totalRequests: 100_000, failedRequests: 10 });
  assert.equal(b.budgetConsumedPct, 100);
  assert.equal(b.meetsTarget, true);
});

test("a global limiter never allows more than burst plus refill, however requests spread across nodes", () => {
  const r = limitScenario(3, 60);
  assert.ok(r.globalLimiterAllowed <= r.maxLegitimate);
  assert.ok(r.perNodeLimiterAllowed > r.globalLimiterAllowed);
});

test("property: for random seeds and node counts the global limit holds", () => {
  const rand = rng(99);
  for (let i = 0; i < 50; i++) {
    const nodes = 1 + Math.floor(rand() * 8);
    const n = 20 + Math.floor(rand() * 200);
    const r = limitScenario(nodes, n);
    assert.ok(r.globalLimiterAllowed <= r.maxLegitimate, `nodes=${nodes} n=${n}`);
  }
});

test("store outage: closed fails requests, open meters nothing, local keeps metering", () => {
  const closed = outageScenario("closed");
  const open = outageScenario("open");
  const local = outageScenario("local");
  assert.ok(closed.failedBecauseStoreDown > 0);
  assert.equal(closed.meetsTarget, false);
  assert.equal(open.failedBecauseStoreDown, 0);
  assert.ok(open.servedWithoutMetering > 0);
  assert.equal(local.servedWithoutMetering, 0);
  assert.ok(local.throttledByPolicy >= closed.throttledByPolicy);
});

test("local fallback is bounded by plan rate split across nodes", () => {
  const store = new SharedStore();
  store.down = true;
  const lim = new GlobalLimiter(store, 4, "local");
  let ok = 0;
  for (let i = 0; i < 100; i++) if (lim.check("t", { ratePerSec: 40, burst: 40 }, 0).allowed) ok++;
  assert.equal(ok, 10);
});

test("single flight collapses a thundering herd to one origin call", async () => {
  const c = await cacheScenario();
  assert.equal(c.originCallsWithSingleFlight, 1);
  assert.equal(c.originCallsWithoutSingleFlight, 200);
});

test("auth: valid, wrong scope, revoked, tampered, missing", () => {
  const [free, pro, revoked, tampered] = demoKeys().map((k) => k.key);
  assert.equal(authenticate(free, "read").ok, true);
  assert.deepEqual(authenticate(free, "write"), { ok: false, status: 403, why: "key lacks the write scope" });
  assert.equal(authenticate(pro, "write").ok, true);
  assert.equal(authenticate(revoked, "read").ok, false);
  assert.equal(authenticate(tampered, "read").ok, false);
  assert.equal(authenticate(undefined, "read").ok, false);
});

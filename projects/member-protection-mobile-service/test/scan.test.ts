import assert from "node:assert/strict";
import { test } from "node:test";
import { Breaker, BREAKER_COOLDOWN_MS, CACHE_TTL_MS, CONCURRENCY, Scanner, SimulatedBroker, makeBrokers } from "../src/scan.ts";

test("concurrent scans of one member share a single run (no stampede)", async () => {
  const s = new Scanner(makeBrokers(), () => 1000);
  const [a, b, c] = await Promise.all([s.scan("alice-ceo"), s.scan("alice-ceo"), s.scan("alice-ceo")]);
  assert.equal(s.runs, 1);
  assert.deepEqual([a.cached, b.cached, c.cached].filter(Boolean).length, 2);
});

test("fan-out never exceeds the concurrency limit", async () => {
  const s = new Scanner(makeBrokers(), () => 1000);
  await s.scan("alice-ceo");
  assert.equal(s.peak, CONCURRENCY);
});

test("cache serves within the TTL and expires after it", async () => {
  let now = 0;
  const s = new Scanner(makeBrokers(), () => now);
  await s.scan("bob-cfo");
  now = CACHE_TTL_MS - 1;
  assert.equal((await s.scan("bob-cfo")).cached, true);
  now = CACHE_TTL_MS + 1;
  assert.equal((await s.scan("bob-cfo")).cached, false);
  assert.equal(s.runs, 2);
});

test("a failing source is isolated: others still report, breaker opens after two failures, then recovers", async () => {
  let now = 0;
  const brokers = makeBrokers();
  const s = new Scanner(brokers, () => now);
  brokers[0]!.failing = true;
  const r1 = await s.scan("alice-ceo", true);
  assert.equal(r1.results[0]!.status, "failed");
  assert.equal(r1.results.filter((x) => x.status === "listed").length, 2);
  await s.scan("alice-ceo", true);
  assert.equal(s.state().breakers["people-search-a"], true);
  const r3 = await s.scan("alice-ceo", true);
  assert.equal(r3.results[0]!.status, "skipped");
  brokers[0]!.failing = false;
  now += BREAKER_COOLDOWN_MS;
  const r4 = await s.scan("alice-ceo", true);
  assert.equal(r4.results[0]!.status, "listed");
  assert.equal(s.state().breakers["people-search-a"], false);
});

test("breaker half-open allows one probe after cooldown", () => {
  let now = 0;
  const b = new Breaker(() => now);
  b.fail();
  b.fail();
  assert.equal(b.allow(), false);
  now = BREAKER_COOLDOWN_MS;
  assert.equal(b.allow(), true);
});

test("simulated broker lists only the seeded member", async () => {
  const b = new SimulatedBroker("people-search-b", 0);
  assert.equal((await b.check("bob-cfo")).listed, true);
  assert.equal((await b.check("alice-ceo")).listed, false);
});

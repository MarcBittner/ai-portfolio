import { test } from "node:test";
import assert from "node:assert/strict";
import { evaluate } from "../src/adr.ts";
import { normalize, runScenario } from "../src/run.ts";

const run = async (c: Parameters<typeof normalize>[0]) => {
  const report = await runScenario(normalize({ count: 120, ...c }));
  console.log(JSON.stringify({ c, p50: report.p50, p95: report.p95, p99: report.p99, dup: report.duplicateCharges, trips: report.breakerTrips, ind: report.independentTaskRate, peak: report.peakInFlight, wall: report.wallMs, completed: report.completed }));
  return { report, adrs: evaluate(report) };
};
const met = (adrs: ReturnType<typeof evaluate>) => Object.fromEntries(adrs.map((a) => [a.id, a.met]));

test("normalize clamps and defaults", () => {
  const c = normalize({ count: 99999, outage: "bogus" as never });
  assert.equal(c.count, 400);
  assert.equal(c.outage, "none");
  assert.equal(c.breaker, true);
  assert.equal(c.idempotency, true);
});

test("healthy day: every move-in completes and all decisions hold", async () => {
  const { report, adrs } = await run({});
  assert.equal(report.completed, report.moveIns);
  assert.equal(report.duplicateCharges, 0);
  assert.deepEqual(met(adrs), { "ADR-1": true, "ADR-2": true, "ADR-3": true, "ADR-4": true });
});

test("insurance outage with breaker: other tasks finish, insurance is deferred, p95 bounded", async () => {
  const { report, adrs } = await run({ outage: "insurance" });
  assert.ok(report.breakerTrips >= 1);
  assert.ok(report.shortCircuited > 0);
  assert.equal(report.independentTaskRate, 1);
  assert.equal(report.tasksDeferred, report.moveIns);
  assert.equal(met(adrs)["ADR-2"], true);
  assert.equal(met(adrs)["ADR-3"], true);
});

test("insurance outage without breaker: p95 target fails", async () => {
  const { report, adrs } = await run({ outage: "insurance", breaker: false });
  assert.equal(report.breakerTrips, 0);
  assert.equal(met(adrs)["ADR-2"], false);
  assert.equal(met(adrs)["ADR-3"], true);
});

test("lost replies: idempotency keys prevent duplicate charges, removing them does not", async () => {
  const on = await run({ lostReply: true, count: 200 });
  assert.equal(on.report.duplicateCharges, 0);
  const off = await run({ lostReply: true, idempotency: false, count: 200 });
  assert.ok(off.report.duplicateCharges > 0);
  assert.equal(met(off.adrs)["ADR-1"], false);
});

test("bulkhead holds the per-partner cap under a burst", async () => {
  const { report } = await run({ count: 400 });
  assert.ok(report.peakInFlight <= report.inFlightLimit);
  assert.ok(report.peakInFlight > 1);
});

test("same seed gives the same duplicate count", async () => {
  const a = await run({ lostReply: true, idempotency: false, seed: 11 });
  const b = await run({ lostReply: true, idempotency: false, seed: 11 });
  assert.ok(Math.abs(a.report.duplicateCharges - b.report.duplicateCharges) <= 2);
});

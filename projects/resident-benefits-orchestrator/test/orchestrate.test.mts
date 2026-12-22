import assert from "node:assert/strict";
import { test } from "node:test";
import { type Scenario, parseScenario, runScenario, scaling } from "../src/app/scenario.mjs";
import { monthlyCharge, open, record, status } from "../src/domain/enrollment.mjs";

const base: Scenario = parseScenario({ moveIns: 400, workers: 64, outage: "internet" });
const failed = (s: Partial<Scenario>) => runScenario({ ...base, ...s }).checks.filter((c) => !c.pass).map((c) => c.name);

test("outbox design meets every check through an outage, lost replies and redelivery", () => {
  assert.deepEqual(failed({}), []);
});

test("sync chain duplicates activations and strands move-ins under the same faults", () => {
  const names = failed({ design: "sync-chain" });
  assert.ok(names.includes("No service is activated twice"));
  assert.ok(names.includes("Every move-in ends ready or assigned to a person"));
});

test("a provider that never recovers hands work to a person instead of losing it", () => {
  const e = record(record(open({ id: "A", unit: "1", services: ["internet", "air-filters"] }), "internet", "needs-person"), "air-filters", "active");
  assert.equal(status(e), "needs-person");
  assert.equal(monthlyCharge(e), 900);
});

test("an active service is never downgraded by a late failure", () => {
  const e = record(open({ id: "A", unit: "1", services: ["internet"] }), "internet", "active");
  assert.equal(record(e, "internet", "needs-person").services.internet, "active");
});

test("more workers reach ready sooner", () => {
  const rows = scaling({ ...base, outage: "none" });
  assert.ok(rows[0]!.readyP95Ms > rows.at(-1)!.readyP95Ms);
});

test("same scenario, same result", () => {
  const strip = () => {
    const { totals, checks } = runScenario(base);
    return { checks, totals: { ...totals, engineMs: 0 } };
  };
  assert.deepEqual(strip(), strip());
});

test("untrusted input is clamped", () => {
  const s = parseScenario({ moveIns: 1e9, workers: -3, outage: "rm -rf", design: 4 });
  assert.deepEqual([s.moveIns, s.workers, s.outage, s.design], [5000, 1, "none", "outbox"]);
});

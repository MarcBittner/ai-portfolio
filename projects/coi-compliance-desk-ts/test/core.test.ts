import assert from "node:assert/strict";
import { test } from "node:test";
import { TENANTS } from "../src/data.ts";
import { evaluate } from "../src/rules.ts";
import { Service } from "../src/service.ts";
import { memoryStore } from "../src/store.ts";
import type { Certificate } from "../src/types.ts";

const TODAY = "2026-12-01";
const city = TENANTS.find((t) => t.id === "riverton-city")!;
const base: Certificate = { _id: "c1", tenantId: city.id, vendor: "V", coverage: "general_liability", limit: 2_000_000, additionalInsured: true, expiresOn: "2027-06-01" };

test("a certificate that meets the tenant's rules is compliant", () => {
  assert.equal(evaluate(base, city, TODAY).status, "compliant");
});

test("the same certificate fails a stricter tenant on limit", () => {
  const r = evaluate({ ...base, limit: 1_000_000 }, city, TODAY);
  assert.equal(r.status, "non_compliant");
  assert.match(r.reasons[0], /below the required 2,000,000/);
});

test("missing additional-insured wording is non-compliant and names the tenant", () => {
  const r = evaluate({ ...base, additionalInsured: false }, city, TODAY);
  assert.equal(r.status, "non_compliant");
  assert.match(r.reasons[0], /City of Riverton is not named/);
});

test("expiry boundaries: today is still valid, yesterday is expired, window edge is expiring", () => {
  assert.equal(evaluate({ ...base, expiresOn: "2026-12-01" }, city, TODAY).status, "expiring");
  assert.equal(evaluate({ ...base, expiresOn: "2026-11-30" }, city, TODAY).status, "expired");
  assert.equal(evaluate({ ...base, expiresOn: "2027-01-15" }, city, TODAY).status, "expiring");
  assert.equal(evaluate({ ...base, expiresOn: "2027-01-16" }, city, TODAY).status, "compliant");
});

test("a coverage type the tenant does not accept is non-compliant", () => {
  const county = TENANTS.find((t) => t.id === "lakeview-county")!;
  assert.equal(evaluate({ ...base, coverage: "umbrella" }, county, TODAY).status, "non_compliant");
});

async function fresh() {
  return Service.create({ today: TODAY });
}

test("the seeded data produces every status for every tenant", async () => {
  const svc = await fresh();
  for (const t of TENANTS) {
    const s = await svc.summary(t.id);
    for (const k of ["compliant", "expiring", "expired", "non_compliant"] as const) assert.ok(s.counts[k] > 0, `${t.id} has no ${k}`);
    assert.equal(s.counts.compliant + s.counts.expiring + s.counts.expired + s.counts.non_compliant, s.total);
  }
});

test("tenant isolation: another tenant's certificate id is not found", async () => {
  const svc = await fresh();
  const { rows } = await svc.page("harbor-properties", "expired", 1, 0);
  assert.equal(await svc.certificate("riverton-city", rows[0]._id), null);
  await assert.rejects(svc.requestRenewal("riverton-city", rows[0]._id, "x"), /not found/);
});

test("a renewal request is recorded once, refused twice, and refused for compliant certificates", async () => {
  const svc = await fresh();
  const { rows } = await svc.page("riverton-city", "expired", 1, 0);
  await svc.requestRenewal("riverton-city", rows[0]._id, "ana");
  await assert.rejects(svc.requestRenewal("riverton-city", rows[0]._id, "ana"), /already requested/);
  const ok = await svc.page("riverton-city", "compliant", 1, 0);
  await assert.rejects(svc.requestRenewal("riverton-city", ok.rows[0]._id, "ana"), /nothing to renew/);
  const trail = await svc.auditTrail("riverton-city", rows[0]._id, 10);
  assert.equal(trail.length, 1);
  assert.equal(trail[0].actor, "ana");
});

test("the audit trail detects an edited event", async () => {
  const svc = await fresh();
  await svc.requestRenewals("lakeview-county", "expired", "ana", 5);
  assert.deepEqual(await svc.verifyAudit("lakeview-county"), { events: 5, intact: true });
  const [first] = await svc.store.audit.find({ tenantId: "lakeview-county" }, { sort: { _id: 1 }, limit: 1 });
  await svc.store.audit.updateOne(first._id, { detail: "edited" });
  assert.equal((await svc.verifyAudit("lakeview-county")).intact, false);
});

test("the index reads a small fraction of what a scan reads, with identical results", async () => {
  const svc = await fresh();
  const b = await svc.benchmark("riverton-city");
  const [scan, indexed] = b.queries;
  assert.equal(scan.docsReturned, indexed.docsReturned);
  assert.equal(scan.docsExamined, b.documents);
  assert.equal(indexed.index, "tenantId_expiresOn");
  assert.ok(indexed.docsExamined * 10 < scan.docsExamined, `${indexed.docsExamined} vs ${scan.docsExamined}`);
});

test("batching turns one query per vendor into one query for all vendors", async () => {
  const b = await (await fresh()).benchmark("harbor-properties");
  assert.ok(b.vendors > 10);
  assert.equal(b.nPlusOne.calls, b.vendors);
  assert.equal(b.batched.calls, 1);
});

const stores = process.env.MONGO_URL ? ["memory", "mongodb"] : ["memory"];

for (const name of stores) {
  test(`store contract (${name}): filters, sort, paging, grouping and explain agree`, async () => {
    const store = name === "mongodb" ? await (await import("../src/mongo.ts")).mongoStore(process.env.MONGO_URL!, "coi_test") : memoryStore();
    try {
      const c = store.certificates;
      await c.createIndex(["tenantId", "expiresOn"]);
      const docs: Certificate[] = ["2026-01-05", "2026-03-01", "2026-02-01", "2026-04-01"].map((d, i) => ({ ...base, _id: `k${i}`, tenantId: i < 3 ? "a" : "b", expiresOn: d, vendor: i % 2 ? "X" : "Y" }));
      await c.insertMany(docs);
      assert.deepEqual((await c.find({ tenantId: "a" }, { sort: { expiresOn: 1 } })).map((d) => d._id), ["k0", "k2", "k1"]);
      assert.deepEqual((await c.find({ tenantId: "a", expiresOn: { $gte: "2026-02-01", $lt: "2026-03-01" } })).map((d) => d._id), ["k2"]);
      assert.deepEqual((await c.find({ tenantId: "a" }, { sort: { expiresOn: 1 }, skip: 1, limit: 1 })).map((d) => d._id), ["k2"]);
      assert.deepEqual(await c.groupCount({ tenantId: "a" }, "vendor"), { Y: 2, X: 1 });
      assert.equal(await c.count({ vendor: { $in: ["X"] } }), 2);
      assert.equal(await c.updateOne("k0", { renewalRequestedOn: "2026-01-01" }), true);
      assert.equal((await c.find({ _id: "k0" }))[0].renewalRequestedOn, "2026-01-01");
      const e = await c.explain({ tenantId: "a", expiresOn: { $lt: "2026-02-15" } });
      assert.equal(e.docsReturned, 2);
    } finally {
      await store.close();
    }
  });
}

import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { createApp } from "../src/server.ts";
import { Service } from "../src/service.ts";

let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp(await Service.create({ today: "2026-12-01" }));
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => {
  server.closeAllConnections();
  server.close();
});

async function gql(query: string, variables?: Record<string, unknown>) {
  const r = await fetch(`${base}/graphql`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  return (await r.json()) as { data?: any; errors?: { message: string }[] };
}

test("health and page", async () => {
  assert.equal((await (await fetch(`${base}/health`)).json()).ok, true);
  assert.match(await (await fetch(base)).text(), /<div id="root">/);
});

test("graphql lists a page of expired certificates with reasons", async () => {
  const r = await gql(`query { certificates(tenant: "riverton-city", status: expired, first: 3) { total rows { id vendor status reasons } } }`);
  assert.equal(r.errors, undefined);
  assert.equal(r.data.certificates.rows.length, 3);
  assert.ok(r.data.certificates.total > 100);
  for (const row of r.data.certificates.rows) {
    assert.equal(row.status, "expired");
    assert.match(row.reasons[0], /expired \d+ days? ago/);
  }
});

test("nested vendorCertificates resolve through one batch for the whole page", async () => {
  const r = await gql(`query { certificates(tenant: "harbor-properties", first: 20) { rows { id vendor vendorCertificates { id vendor status } } } }`);
  assert.equal(r.errors, undefined);
  for (const row of r.data.certificates.rows) {
    assert.ok(row.vendorCertificates.length >= 1);
    assert.ok(row.vendorCertificates.every((c: { vendor: string }) => c.vendor === row.vendor));
  }
});

test("renewal mutation through graphql shows in the audit trail", async () => {
  const list = await gql(`query { certificates(tenant: "lakeview-county", status: expiring, first: 1) { rows { id } } }`);
  const id = list.data.certificates.rows[0].id;
  const m = await gql(`mutation($id: ID!) { requestRenewal(tenant: "lakeview-county", certificateId: $id, actor: "ana") { renewalRequestedOn } }`, { id });
  assert.equal(m.data.requestRenewal.renewalRequestedOn, "2026-12-01");
  const a = await gql(`query($id: ID!) { audit(tenant: "lakeview-county", certificateId: $id) { action actor } verifyAudit(tenant: "lakeview-county") { intact } }`, { id });
  assert.deepEqual(a.data.audit, [{ action: "renewal_requested", actor: "ana" }]);
  assert.equal(a.data.verifyAudit.intact, true);
});

test("bad input is refused with a message, not a crash", async () => {
  assert.match((await gql(`query { summary(tenant: "nope") { total } }`)).errors![0].message, /unknown tenant/);
  assert.ok((await gql(`query { certificates(tenant: "x", status: bogus) { total } }`)).errors);
  const r = await fetch(`${base}/graphql`, { method: "POST", body: "{not json" });
  assert.equal(r.status, 400);
  const big = await fetch(`${base}/graphql`, { method: "POST", body: "x".repeat(20_000) });
  assert.equal(big.status, 413);
});

test("single certificate query is tenant scoped", async () => {
  const list = await gql(`query { certificates(tenant: "harbor-properties", first: 1) { rows { id } } }`);
  const id = list.data.certificates.rows[0].id;
  assert.equal((await gql(`query($id: ID!) { certificate(tenant: "harbor-properties", id: $id) { id vendorCertificates { id } } }`, { id })).data.certificate.id, id);
  assert.equal((await gql(`query($id: ID!) { certificate(tenant: "riverton-city", id: $id) { id } }`, { id })).data.certificate, null);
});

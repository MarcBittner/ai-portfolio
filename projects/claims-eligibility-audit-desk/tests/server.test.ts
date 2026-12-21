import assert from "node:assert/strict";
import { createServer, Server } from "node:http";
import { after, before, test } from "node:test";
import { handle } from "../src/server";

let srv: Server;
let base = "";
before(async () => {
  srv = createServer(handle);
  await new Promise<void>((r) => srv.listen(0, r));
  base = `http://127.0.0.1:${(srv.address() as { port: number }).port}`;
});
after(() => srv.close());

async function call(path: string, role: string | undefined, body?: unknown, session = "t1") {
  const headers: Record<string, string> = { "x-session": session, "content-type": "application/json" };
  if (role) headers["x-role"] = role;
  const r = await fetch(base + path, { method: body === undefined ? "GET" : "POST", headers, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, json: (await r.json()) as Record<string, any> };
}

test("health", async () => {
  assert.equal((await call("/health", undefined)).status, 200);
});

test("no role, no data", async () => {
  assert.equal((await call("/api/claims", undefined)).status, 401);
});

test("claims come back masked; the auditor cannot reveal and the attempt is logged", async () => {
  const claims = (await call("/api/claims", "care_coordinator", undefined, "s2")).json.claims;
  assert.match(claims[0].patient, /^\w\*\*\* /);
  const denied = await call("/api/reveal", "compliance_auditor", { claimId: claims[0].id, reason: "curious about this one" }, "s2");
  assert.equal(denied.status, 403);
  const log = (await call("/api/audit", "compliance_auditor", undefined, "s2")).json;
  assert.ok(log.rows.some((r: any) => r.action === "reveal.denied"));
  assert.equal(log.chain.ok, true);
});

test("reveal needs a reason, and the third reveal raises an alert", async () => {
  const claims = (await call("/api/claims", "billing_analyst", undefined, "s3")).json.claims;
  assert.equal((await call("/api/reveal", "billing_analyst", { claimId: claims[0].id, reason: "x" }, "s3")).status, 400);
  let last: any;
  for (let i = 0; i < 3; i++) last = await call("/api/reveal", "billing_analyst", { claimId: claims[i].id, reason: "payment dispute follow-up" }, "s3");
  assert.equal(last.status, 200);
  assert.equal(last.json.alerts.length, 1);
});

test("ad hoc SQL: a gated agent proposal is refused with reasons, a safe one runs", async () => {
  const bad = await call("/api/sql", "billing_analyst", { sql: "DELETE FROM claims" }, "s4");
  assert.equal(bad.status, 422);
  const ok = await call("/api/sql", "billing_analyst", { sql: "SELECT cpt, COUNT(*) AS n FROM v_claims GROUP BY cpt" }, "s4");
  assert.equal(ok.status, 200);
  assert.ok(ok.json.rows.length > 0);
  assert.equal((await call("/api/sql", "care_coordinator", { sql: "SELECT 1" }, "s4")).status, 403);
});

test("migration through the API: out-of-order step is a 409 and care coordinators cannot run it", async () => {
  assert.equal((await call("/api/migration/step", "care_coordinator", { action: "expand" }, "s5")).status, 403);
  assert.equal((await call("/api/migration/step", "billing_analyst", { action: "cutover" }, "s5")).status, 409);
  const r = await call("/api/migration/step", "billing_analyst", { action: "expand" }, "s5");
  assert.equal(r.status, 200);
  assert.equal(r.json.phase, "expanded");
});

test("tamper check: the database refuses to edit an audit row", async () => {
  const r = await call("/api/audit/tamper", "compliance_auditor", {}, "s6");
  assert.equal(r.json.refused, true);
});

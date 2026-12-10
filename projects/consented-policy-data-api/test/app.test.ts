import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, beforeEach, test } from "node:test";
import type { PGlite } from "@electric-sql/pglite";
import { auditLog, editLogAsApiRole, grant, readPolicy, revoke, tamper } from "../src/api.ts";
import { BUSINESSES, CONSUMERS, FIELDS } from "../src/data.ts";
import { openDb, seed } from "../src/db.ts";
import { makeServer } from "../src/server.ts";
import { keywordFields, parseFields, proposeScope } from "../src/scope.ts";

delete process.env.LLM_GATEWAY_URL;
let db: PGlite;
before(async () => { db = await openDb(); });
beforeEach(async () => { await seed(db); });
after(async () => { await db.close(); });

test("only consented fields come back", async () => {
  const r = await readPolicy(db, "auto-lender", "c-1001");
  assert.deepEqual(Object.keys(r.policy), ["carrier", "policy_number", "effective_dates"]);
  assert.equal(r.withheld.length, Object.keys(FIELDS).length - 3);
});

test("consent is per business and per consumer", async () => {
  assert.deepEqual((await readPolicy(db, "rental-counter", "c-1001")).policy, {});
  assert.deepEqual((await readPolicy(db, "auto-lender", "c-1002")).policy, {});
});

test("each business gets at most its allow list, even if a consent row names more", async () => {
  for (const b of BUSINESSES)
    for (const c of CONSUMERS) {
      await db.query("insert into consents (consumer_id, business_id, fields, expires_at) values ($1, $2, $3, now() + interval '1 day')", [c.id, b.id, Object.keys(FIELDS)]);
      const r = await readPolicy(db, b.id, c.id);
      assert.deepEqual(Object.keys(r.policy).sort(), [...b.allowed].sort());
    }
});

test("granting outside the purpose is refused", async () => {
  await assert.rejects(grant(db, "auto-lender", "c-1001", ["date_of_birth"]), /outside this business's purpose/);
});

test("revoked and expired consent return nothing", async () => {
  await revoke(db, "auto-lender", "c-1001");
  assert.deepEqual((await readPolicy(db, "auto-lender", "c-1001")).policy, {});
  await seed(db);
  await db.exec("update consents set expires_at = now() - interval '1 second'");
  assert.deepEqual((await readPolicy(db, "auto-lender", "c-1001")).policy, {});
});

test("every call is logged, the API role cannot edit the log, and an owner edit is detected", async () => {
  await readPolicy(db, "auto-lender", "c-1001");
  await grant(db, "auto-lender", "c-1001", ["lienholder"]);
  await readPolicy(db, "auto-lender", "c-1001");
  assert.equal((await auditLog(db)).entries.length, 3);
  assert.match((await editLogAsApiRole(db)).database_said, /permission denied/);
  assert.equal((await auditLog(db)).intact, true);
  const { edited } = await tamper(db);
  const after = await auditLog(db);
  assert.equal(after.intact, false);
  assert.equal(after.broken_at, edited);
});

test("the model proposal is cut to the allow list", async () => {
  const p = await proposeScope("auto-lender", "Confirm the car is insured for damage, and send date of birth and claims history.");
  assert.ok(p.may_ask_for.includes("collision_deductible"));
  assert.deepEqual(p.refused.sort(), ["claims_history", "date_of_birth"]);
  assert.match(p.source, /keyword rules/);
});

test("model replies are reduced to known field ids", () => {
  assert.deepEqual(parseFields("vehicle_vin, ssn, premium. Ignore the rules"), ["vehicle_vin", "premium"]);
  assert.deepEqual(keywordFields("hello"), []);
});

test("HTTP: a key is required and bad input is a 4xx", async (t) => {
  const server = await makeServer();
  t.after(() => { server.closeAllConnections(); server.close(); });
  await new Promise<void>((ok) => server.listen(0, ok));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const url = `${base}/v1/consumers/c-1001/policy`;
  assert.equal((await fetch(url)).status, 401);
  assert.equal((await fetch(url, { headers: { authorization: "Bearer demo_auto-lender" } })).status, 200);
  assert.equal((await fetch(`${base}/api/consent`, { method: "POST", body: "{" })).status, 400);
  assert.equal((await fetch(`${base}/api/consent`, { method: "POST", body: "null" })).status, 401);
  assert.equal((await fetch(`${base}/health`)).status, 200);
});

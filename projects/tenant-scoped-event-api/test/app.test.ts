import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { sign, verify } from "../src/jwt.ts";
import { createApp } from "../src/server.ts";

let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const api = (path: string, init: RequestInit = {}) => fetch(base + path, init);
const tokenFor = async (tenant: string, scope?: string) =>
  ((await (await api("/api/token", { method: "POST", body: JSON.stringify({ tenant, scope }) })).json()) as any).token as string;
const bearer = (t: string, extra: Record<string, string> = {}) => ({ authorization: `Bearer ${t}`, ...extra });
const order = (t: string, key: string, body: object) =>
  api("/api/orders", { method: "POST", headers: bearer(t, { "idempotency-key": key }), body: JSON.stringify(body) });

test("jwt: only a well-formed token for this issuer, audience and algorithm verifies", () => {
  const claims = { iss: "https://idp.demo.invalid", aud: "platform-api", sub: "u", tenant: "abc-corp", scope: "orders:read", exp: 2000 };
  assert.equal(verify(sign(claims, "k"), "k", 1000).ok, true);
  assert.equal(verify(sign(claims, "k"), "other", 1000).ok, false);
  assert.equal(verify(sign(claims, "k"), "k", 2000).ok, false);
  assert.equal(verify(sign({ ...claims, aud: "x" }, "k"), "k", 1000).ok, false);
  assert.equal(verify(sign({ ...claims, tenant: "" }, "k"), "k", 1000).ok, false);
  assert.equal(verify(sign(claims, "k", { alg: "none" }), "k", 1000).ok, false);
  const t = sign(claims, "k").split(".");
  const forged = `${t[0]}.${Buffer.from(JSON.stringify({ ...claims, tenant: "other-corp" })).toString("base64url")}.${t[2]}`;
  assert.equal(verify(forged, "k", 1000).ok, false);
});

test("every built-in isolation check passes", async () => {
  const checks = (await (await api("/api/isolation")).json()) as any[];
  assert.ok(checks.length >= 10);
  assert.deepEqual(checks.filter((c) => !c.pass), []);
});

test("an order needs a token, and the tenant comes from the token alone", async () => {
  assert.equal((await api("/api/orders")).status, 401);
  const a = await tokenFor("harbor-fuel");
  const r = await order(a, "k-spoof", { order_no: "S-1", amount_cents: 500, tenant_id: "northline-stores" });
  assert.equal(r.status, 201);
  const id = ((await r.json()) as any).id;
  const b = await tokenFor("northline-stores");
  assert.equal((await api(`/api/orders/${id}`, { headers: bearer(b) })).status, 404);
  assert.equal((await api(`/api/orders/${id}`, { headers: bearer(a, { "x-tenant-id": "northline-stores" }) })).status, 200);
});

test("a repeated Idempotency-Key returns the same order and posts the ledger once", async () => {
  const a = await tokenFor("harbor-fuel");
  const first = await order(a, "k-once", { order_no: "ONCE-1", amount_cents: 10000 });
  const second = await order(a, "k-once", { order_no: "ONCE-1", amount_cents: 10000 });
  assert.equal(first.status, 201);
  assert.equal(second.status, 200);
  assert.equal(second.headers.get("idempotent-replay"), "true");
  const id = ((await first.json()) as any).id;
  assert.equal(((await second.json()) as any).id, id);
  await api("/api/worker/run", { method: "POST" });
  const ledger = (await (await api("/api/ledger", { headers: bearer(a) })).json()) as any[];
  const lines = ledger.filter((l) => l.order_id === id);
  assert.equal(lines.length, 3);
  assert.equal(lines.find((l) => l.account === "tax_payable").credit_cents, 825);
  assert.equal(lines.find((l) => l.account === "receivable").debit_cents, 10825);
});

test("a read-only token cannot create orders", async () => {
  const ro = await tokenFor("harbor-fuel", "orders:read");
  assert.equal((await order(ro, "k-ro", { order_no: "R", amount_cents: 1 })).status, 403);
  assert.equal((await api("/api/orders", { headers: bearer(ro) })).status, 200);
});

test("a message that keeps failing lands in its own tenant's dead-letter queue after three receives", async () => {
  const t = await tokenFor("tidewater-oil");
  assert.equal((await order(t, "k-poison", { order_no: "TW-1", amount_cents: 5000 })).status, 201);
  for (let i = 0; i < 4; i++) {
    await api("/api/worker/run", { method: "POST" });
    await api("/api/worker/wait", { method: "POST" });
  }
  const mine = (await (await api("/api/dead-letters", { headers: bearer(t) })).json()) as any[];
  assert.equal(mine.length, 1);
  assert.equal(mine[0].receives, 3);
  const other = await tokenFor("harbor-fuel");
  assert.deepEqual(await (await api("/api/dead-letters", { headers: bearer(other) })).json(), []);
});

test("the migrated SQL function matches the TypeScript port, and the check catches a port that truncates", async () => {
  const good = (await (await api("/api/parity?port=faithful")).json()) as any;
  assert.equal(good.mismatches, 0);
  assert.ok(good.cases >= 70);
  const bad = (await (await api("/api/parity?port=truncating")).json()) as any;
  assert.ok(bad.mismatches > 0);
  assert.ok(bad.examples.length > 0);
});

test("bad input is refused", async () => {
  const a = await tokenFor("harbor-fuel");
  assert.equal((await order(a, "k-bad", { order_no: "X", amount_cents: -5 })).status, 400);
  assert.equal((await api("/api/orders", { method: "POST", headers: bearer(a), body: JSON.stringify({ order_no: "X", amount_cents: 5 }) })).status, 400);
  assert.equal((await api("/api/token", { method: "POST", body: JSON.stringify({ tenant: "nobody" }) })).status, 400);
  assert.equal((await api("/api/nope")).status, 404);
});

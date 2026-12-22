import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { TENANTS } from "../src/data.ts";
import { legacyPrice } from "../src/legacy.ts";
import { createApp } from "../src/server.ts";

let base = "";
let server: Awaited<ReturnType<typeof createApp>>;
before(async () => {
  server = await createApp();
  await new Promise<void>((r) => server.listen(0, r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

async function call(token: string, path: string, body?: unknown) {
  const r = await fetch(base + path, { method: body ? "POST" : "GET", headers: { authorization: `Bearer ${token}` }, body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, body: (await r.json()) as any };
}
const token = async (tenant: string) => (await call("", "/api/token", { tenant })).body.token as string;

test("legacy rules give hand-worked prices", () => {
  const t = TENANTS[0];
  const price = (sku: string, store = 0) => legacyPrice(t.items.find((i) => i.sku === sku)!, t.overrides.find((o) => o.sku === sku && o.store === t.stores[store]), t.promos);
  assert.equal(price("UNL87"), 3239); // 2411 + 250 + 574 = 3235 -> 3.23 and 9/10
  assert.equal(price("cff-12"), 1350); // promo stored as CFF-12
  assert.equal(price("WTR-1L"), 740); // override 1.49 at 50% off = 74.5 cents -> 74
  assert.equal(price("CHIPS", 1), 2290); // override 0 is ignored
});

test("the first draft differs for each missed rule and the corrected port matches", async () => {
  for (const t of TENANTS) {
    const k = await token(t.id);
    const draft = (await call(k, "/api/parity?port=draft")).body;
    assert.equal(draft.compared, 24);
    const rules = new Set(draft.diffs.map((d: any) => d.rule));
    assert.ok(!rules.has("unexplained"));
    for (const word of ["9/10", "half to even", "without case", "override of 0"]) assert.ok([...rules].some((r: any) => r.includes(word)), `${t.id} ${word}`);
    assert.deepEqual((await call(k, "/api/parity?port=faithful")).body.diffs, []);
  }
});

test("a chain moves only with zero differences, through shadow, and can roll back", async () => {
  const k = await token("mesa-stop");
  const path = "/api/prices?store=mesa-stop-1";
  assert.equal((await call(k, "/api/route", { route: "shadow", port: "draft" })).status, 409);
  assert.equal((await call(k, "/api/route", { route: "new", port: "faithful" })).status, 409);
  const legacy = (await call(k, path)).body;
  assert.equal((await call(k, "/api/route", { route: "shadow", port: "faithful" })).status, 200);
  assert.equal((await call(k, "/api/route", { route: "new", port: "faithful" })).status, 200);
  const cloud = (await call(k, path)).body;
  assert.equal(cloud.servedBy, "cloud platform");
  assert.deepEqual(cloud.prices, legacy.prices);
  assert.equal((await call(k, "/api/route", { route: "legacy" })).status, 200);
});

test("published price changes apply once and redelivery is ignored", async () => {
  const k = await token("north-pump");
  const change = { store: "north-pump-1", sku: "cff-12", priceMills: 1790 };
  assert.equal((await call(k, "/api/price-changes", change)).status, 201);
  assert.equal((await call(k, "/api/price-changes", { ...change, priceMills: 1890 })).body.version, 2);
  const first = (await call(k, "/api/publish", {})).body;
  assert.deepEqual(first.results.map((r: any) => r.result), ["written", "written"]);
  const again = (await call(k, "/api/publish", { redeliver: true })).body;
  assert.deepEqual(again.results.map((r: any) => r.result), ["stale", "stale"]);
  assert.equal(again.table[0].priceMills, 1890);
  assert.deepEqual((await call(k, "/api/parity?port=faithful")).body.diffs, []);
});

test("the Parquet object reads back with the same rows and total", async () => {
  const r = (await call(await token("harbor-fuel"), "/api/lake/export", {})).body;
  assert.equal(r.key, "prices/tenant=harbor-fuel/dt=2026-01-15/price-book.parquet");
  assert.equal(r.rowsRead, 24);
  assert.equal(r.sumRead, r.sumWritten);
});

test("tenants are isolated and a token is required", async () => {
  const k = await token("harbor-fuel");
  for (const c of (await call(k, "/api/isolation")).body) assert.ok(c.pass, c.check);
  assert.equal((await call(k, "/api/prices?store=mesa-stop-1")).status, 404);
  assert.equal((await call("nope", "/api/parity")).status, 401);
});

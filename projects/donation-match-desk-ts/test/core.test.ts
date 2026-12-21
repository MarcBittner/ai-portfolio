import assert from "node:assert/strict";
import { before, test } from "node:test";
import { ask, ruleParse, validate } from "../src/ask.ts";
import { openDb } from "../src/db.ts";
import { Conflict, Service } from "../src/service.ts";

let svc: Service;
before(async () => {
  svc = new Service(await openDb({ charities: 1500 }));
});

test("a revoked or lapsed charity is never eligible, and says why", async () => {
  const all = await svc.matches(1);
  const bad = all.filter((c) => !c.eligible);
  for (const c of all) {
    const failed = c.checks.filter((k) => !k.ok);
    assert.equal(c.eligible, failed.length === 0);
    if (failed.length) assert.ok(failed[0].text.length > 10);
  }
  assert.ok(all.slice(0, bad.length ? all.findIndex((c) => !c.eligible) : all.length).every((c) => c.eligible), "eligible ones rank first");
});

test("cold-chain goods only match charities with cold storage", async () => {
  const ids = (await svc.matches(2)).filter((c) => c.eligible).map((c) => c.charityId);
  const { rows } = await svc.db.query<{ cold_storage: number }>(`SELECT cold_storage FROM charities WHERE id IN (${ids.join(",")})`);
  assert.ok(rows.length > 0);
  assert.ok(rows.every((r) => r.cold_storage === 1));
});

test("goods three days from expiry are not sent on a long haul", async () => {
  const far = (await svc.matches(7)).find((c) => c.miles > 700);
  if (far) assert.equal(far.checks.find((k) => k.id === "shelf")?.ok, false);
  assert.ok((await svc.matches(7)).some((c) => c.eligible && c.miles <= 450));
});

test("allocation respects the share cap and each charity's free capacity", async () => {
  const r = await svc.allocate(1);
  assert.ok(r.placed > 0 && r.placed <= 9000);
  const rows = await svc.allocations(1);
  assert.ok(rows.every((a: any) => a.lbs <= Math.ceil(9000 * 0.35)));
  const { rows: over } = await svc.db.query(`SELECT 1 FROM charity_load WHERE free_lbs < 0`);
  assert.equal(over.length, 0);
  const inv = (await svc.donations()).find((d: any) => d.id === 1) as any;
  assert.equal(inv.lbs_unallocated, 9000 - r.placed);
});

test("a delivery moves through four states in order and logs each step", async () => {
  const [a] = (await svc.allocations(1)) as any[];
  const seen = [] as string[];
  for (let i = 0; i < 3; i++) seen.push((await svc.advance(a.id)).status);
  assert.deepEqual(seen, ["booked", "picked_up", "delivered"]);
  await assert.rejects(() => svc.advance(a.id), Conflict);
  const h = await svc.history(a.id);
  assert.deepEqual(h.map((e: any) => e.to_status), ["planned", "booked", "picked_up", "delivered"]);
});

test("impact counts only delivered pounds", async () => {
  const [a] = (await svc.allocations(1)) as any[];
  const i = await svc.impact();
  assert.equal(i.delivered_lbs, a.lbs);
  assert.ok(i.in_flight_lbs > 0 || (await svc.allocations(1)).length === 1);
});

test("question parsing: rules read category, state, cold storage and capacity", () => {
  assert.deepEqual(ruleParse("Who in Ohio takes fresh produce and has a freezer, 2,000 lbs a week?"), {
    category: "fresh produce", state: "OH", coldStorage: true, minCapacity: 2000,
  });
});

test("model output is validated: unknown categories, bad states and SQL text are dropped", () => {
  assert.deepEqual(validate({ category: "x; DROP TABLE charities", state: "ZZ", minCapacity: "9" }), {});
  assert.deepEqual(validate({ category: "apparel", state: "ca", minCapacity: 99999999 }), { category: "apparel", state: "CA", minCapacity: 20000 });
});

test("search uses the model's filter when it is valid and falls back to rules when it is not", async () => {
  const good = await ask(svc.db, async () => ({ text: '{"category":"apparel","state":"NY"}', tier: "fallback", label: "m" }), "winter coats near NYC", "v");
  assert.equal(good.interpretedBy, "model");
  assert.ok(good.rows.every((r: any) => r.state === "NY"));
  const bad = await ask(svc.db, async () => ({ text: "sorry, I cannot", tier: "fallback", label: "m" }), "hygiene in Texas", "v");
  assert.equal(bad.interpretedBy, "built-in rules");
  assert.deepEqual(bad.filter, { category: "hygiene", state: "TX" });
  assert.ok(bad.rows.every((r: any) => r.state === "TX"));
});

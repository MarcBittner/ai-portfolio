import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { approve, getLot, getLots, impact, inventory, plan } from "../src/allocate.ts";
import { checks, failed } from "../src/compliance.ts";
import { openDb } from "../src/db.ts";
import { evaluate, randomRun } from "../src/evaluate.ts";
import { explain, grounded } from "../src/explain.ts";
import { applyFilter, parseRequest, parseWithRules, validate } from "../src/search.ts";
import { createApp } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) }).then((r) => r.json());

test("the oat-milk lot goes only to charities that take dairy, and the split adds up to the lot", async () => {
  const db = await openDb();
  const p = await plan(db, (await getLot(db, "L1"))!);
  assert.deepEqual(p.lines.map((l) => l.charity_id).sort(), ["c1", "c3"]);
  assert.ok(p.excluded.find((e) => e.charity_id === "c2")!.why.join().includes("does not accept"));
  assert.ok(p.excluded.find((e) => e.charity_id === "c4")!.why.join().includes("does not accept"));
  assert.equal(p.lines.reduce((s, l) => s + l.units, 0) + p.unplaced, p.lot.remaining);
});

test("a lapsed tax-exempt status blocks the donation", async () => {
  const db = await openDb();
  const lot = (await getLot(db, "L3"))!;
  const p = await plan(db, lot);
  assert.ok(p.excluded.find((e) => e.charity_id === "c6")!.why.join().includes("tax-exempt status ends"));
  const r = await approve(db, "L3", "c6", 100);
  assert.equal(r.ok, false);
  assert.match(r.why, /tax-exempt/);
});

test("chilled goods never go to a charity without cold storage, hazardous goods only to a cleared one", async () => {
  const db = await openDb();
  const cold = failed(checks((await getLot(db, "L4"))!, (await db.query<any>("select * from charities where id='c2'")).rows[0], 100, 0));
  assert.ok(cold.some((c) => c.id === "cold_chain"));
  const bad = await approve(db, "L5", "c3", 100);
  assert.equal(bad.ok, false);
  const ok = await approve(db, "L5", "c4", 100);
  assert.equal(ok.ok, true);
});

test("shelf life: pasta with 15 days left is refused by a charity that needs 30", async () => {
  const db = await openDb();
  const r = await approve(db, "L7", "c4", 500);
  assert.equal(r.ok, false);
  assert.match(r.why, /shelf life/);
  assert.equal((await approve(db, "L7", "c2", 500)).ok, true);
});

test("two approvals that together exceed the lot: exactly one succeeds and stock stays consistent", async () => {
  const db = await openDb();
  const [a, b] = await Promise.all([approve(db, "L6", "c3", 2000), approve(db, "L6", "c1", 1000)]);
  assert.equal(Number(a.ok) + Number(b.ok), 1);
  const lost = a.ok ? b : a;
  assert.match(lost.why, /units left|no longer/);
  const inv = await inventory(db);
  assert.equal(inv.units - inv.remaining, inv.allocated);
});

test("weekly capacity is enforced across approvals", async () => {
  const db = await openDb();
  assert.equal((await approve(db, "L2", "c5", 3000)).ok, true);
  const r = await approve(db, "L2", "c5", 1000);
  assert.equal(r.ok, false);
  assert.match(r.why, /pallets this week/);
});

test("the plan never places more than the lot holds or more than a charity needs", async () => {
  const db = await openDb();
  for (const lot of await getLots(db)) {
    const p = await plan(db, lot);
    assert.ok(p.lines.reduce((s, l) => s + l.units, 0) <= lot.remaining);
    for (const l of p.lines) assert.ok(l.checks.every((c) => c.ok), `${lot.id} to ${l.charity_id}`);
  }
});

test("impact report adds up from the allocations", async () => {
  const db = await openDb();
  await approve(db, "L2", "c1", 2000);
  await approve(db, "L3", "c4", 500);
  const r = await impact(db);
  assert.equal(r.total.units, 2500);
  assert.equal(r.total.meals, 5000);
  assert.equal(r.total.value_cents, 2000 * 120 + 500 * 300);
});

test("random approvals, valid and not, keep the ledger consistent and break no rule", async () => {
  const r = await evaluate(25);
  assert.equal(r.random.consistent, 25);
  assert.ok(r.search.every((s) => s.ok), JSON.stringify(r.search.filter((s) => !s.ok)));
});

test("the same runs fail when the checks are bypassed, so the test can catch a regression", async () => {
  const db = await openDb();
  let bad = 0;
  for (let seed = 1; seed <= 20; seed++) if (!(await randomRun(db, seed, false)).ok) bad++;
  assert.ok(bad > 10, `only ${bad} failed`);
});

test("search: a model cannot invent a category or region", () => {
  assert.equal(validate({ category: "electronics" }), null);
  assert.equal(validate({ region: "MARS" }), null);
  assert.equal(validate({ expires_within_days: -3 }), null);
  assert.deepEqual(validate({ category: "dairy", region: "nj", needs_cold: true }), { category: "dairy", region: "NJ", needs_cold: true });
  assert.equal(validate("dairy"), null);
});

test("search: keyword rules read the sample requests and find the right lots", async () => {
  const db = await openDb();
  const lots = await getLots(db);
  const f = parseWithRules("chilled yogurt or milk in New Jersey");
  assert.deepEqual(applyFilter(lots, f, "2026-12-21").map((l) => l.id), ["L1", "L6"]);
  const s = await parseRequest("salad kits in NYC expiring within 7 days");
  assert.match(s.source, /no model configured/);
  assert.deepEqual(applyFilter(lots, s.filter, "2026-12-21").map((l) => l.id), ["L4"]);
});

test("a note that quotes a figure or charity not in the plan is rejected", async () => {
  const db = await openDb();
  const p = await plan(db, (await getLot(db, "L2"))!);
  const good = `${p.lines[0].units} units go to ${p.lines[0].charity}.`;
  assert.equal(grounded(good, p), true);
  assert.equal(grounded(`${p.lines[0].charity} gets 99999 units.`, p), false);
  assert.equal(grounded("Everything goes to Somewhere Else.", p), false);
  assert.equal((await explain(p, true)).replaced, false);
});

test("API: search, plan, refused override, approve, advance, impact", async () => {
  await post("/api/reset", {});
  const found = await post("/api/search", { text: "hand soap from Newark" });
  assert.deepEqual(found.lot_ids, ["L3"]);
  const p = await post("/api/plan", { lot_id: "L3" });
  assert.ok(p.plan.lines.length > 0);
  assert.match(p.note.source, /built-in/);
  const refused = await post("/api/approve", { lot_id: "L3", charity_id: "c6", units: 200 });
  assert.equal(refused.ok, false);
  const line = p.plan.lines[0];
  const ok = await post("/api/approve", { lot_id: "L3", charity_id: line.charity_id, units: line.units });
  assert.equal(ok.ok, true);
  assert.equal(ok.state.impact.total.units, line.units);
  const id = ok.state.shipments[0].id;
  assert.equal((await post("/api/advance", { id })).state.shipments[0].status, "in_transit");
  assert.equal((await post("/api/advance", { id })).state.shipments[0].status, "delivered");
  assert.equal((await post("/api/advance", { id })).ok, false);
  assert.equal((await fetch(base + "/health")).status, 200);
  assert.equal((await fetch(base + "/nope")).status, 404);
});

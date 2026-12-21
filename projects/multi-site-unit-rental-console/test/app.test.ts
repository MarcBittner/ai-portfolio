import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";
import { reviewPatch, SAMPLES } from "../src/review.ts";
import { forecast } from "../src/sprint.ts";
import { delinquent, setIndex } from "../src/incident.ts";

const app = createApp({ size: { facilities: 3, unitsPer: 200 } });
let base = "";
before(async () => {
  await new Promise<void>((r) => app.listen(0, r));
  base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
after(() => app.close());

const get = async (p: string) => (await fetch(base + p)).json() as Promise<any>;
const post = (p: string, body: unknown, method = "POST") =>
  fetch(base + p, { method, headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

test("keyset pages never repeat a unit and only list available units", async () => {
  const seen = new Set<number>();
  let after = 0;
  for (let i = 0; i < 4; i++) {
    const r = await get(`/api/units?facility=2&limit=10&after=${after}`);
    for (const u of r.units) {
      assert.ok(!seen.has(u.id));
      seen.add(u.id);
      assert.equal(u.facility_id, 2);
    }
    if (r.next === null) break;
    after = r.next;
  }
  assert.ok(seen.size >= 10);
});

test("search uses the composite index, not a table scan", async () => {
  const r = await get("/api/units?facility=1&minSqft=50");
  assert.match(r.plan.join(" "), /SEARCH units USING/);
  assert.doesNotMatch(r.plan.join(" "), /SCAN units/);
});

test("reserving a unit twice gives 409 and leaves one active lease", async () => {
  const unit = (await get("/api/units?limit=1")).units[0];
  const a = await post("/api/leases", { unitId: unit.id, tenantName: "First Tenant" });
  const b = await post("/api/leases", { unitId: unit.id, tenantName: "Second Tenant" });
  assert.equal(a.status, 201);
  assert.equal(b.status, 409);
  const n = app.db.prepare("SELECT COUNT(*) AS n FROM leases WHERE unit_id = ? AND status = 'active'").get(unit.id) as { n: number };
  assert.equal(n.n, 1);
  assert.equal((await post("/api/leases", { unitId: 99999999, tenantName: "Nobody" })).status, 404);
  assert.equal((await post("/api/leases", { unitId: unit.id, tenantName: "x" })).status, 400);
});

test("both delinquency reports agree, and the join needs far fewer queries", () => {
  setIndex(app.db, false);
  const slow = delinquent(app.db, 1, "per_lease");
  const fast = delinquent(app.db, 1, "joined");
  assert.ok(slow.count > 0);
  assert.equal(slow.count, fast.count);
  assert.deepEqual(slow.rows, fast.rows);
  assert.ok(slow.queries > 100 && fast.queries === 1);
  assert.doesNotMatch(slow.plan.join(" "), /idx_payments_lease/);
  setIndex(app.db, true);
  assert.deepEqual(delinquent(app.db, 1, "joined").rows, fast.rows);
  assert.match(delinquent(app.db, 1, "per_lease").plan.join(" "), /idx_payments_lease/);
});

test("the review blocks the hotfix and approves the reviewed patch", async () => {
  const bad = reviewPatch(SAMPLES.hotfix.patch).map((f) => f.rule);
  for (const r of ["sql-concat", "query-in-loop", "select-star", "debug-log", "no-test"]) assert.ok(bad.includes(r), r);
  assert.equal(reviewPatch(SAMPLES.fixed.patch).length, 0);
  const r = await (await post("/api/review", { patch: SAMPLES.hotfix.patch })).json() as any;
  assert.equal(r.verdict, "changes_requested");
  assert.equal((await post("/api/review", { patch: "x" })).status, 400);
});

test("sprint forecast flags a commitment that cannot land, clears when scope is cut, and flags a surprise add", async () => {
  assert.equal(forecast([{ points: 10, status: "done" }, { points: 10, status: "todo" }]).status, "on_track");
  assert.equal(forecast([{ points: 10, status: "done" }, { points: 11, status: "todo" }]).status, "at_risk");
  const start = await get("/api/sprint");
  assert.equal(start.forecast.status, "at_risk");
  let cut: any = start;
  for (const i of start.items.filter((x: any) => x.status === "todo" && x.points <= 3)) {
    cut = await (await fetch(`${base}/api/sprint/items/${i.id}`, { method: "DELETE" })).json();
  }
  assert.equal(cut.forecast.status, "on_track");
  const added = await (await post("/api/sprint/items", { title: "Surprise ask", points: 13 })).json() as any;
  assert.equal(added.forecast.committed, cut.forecast.committed + 13);
  assert.equal(added.forecast.status, "at_risk");
  assert.equal((await fetch(`${base}/api/sprint/items/9999`, { method: "DELETE" })).status, 404);
  assert.equal((await post("/api/sprint/items/9999", { status: "done" }, "PATCH")).status, 404);
  assert.equal((await post("/api/sprint/items/1", { status: "bogus" }, "PATCH")).status, 400);
});

test("bad parameters are 400 with a code", async () => {
  const r = await fetch(base + "/api/units?limit=0");
  assert.equal(r.status, 400);
  assert.equal(((await r.json()) as any).error, "bad_param");
  assert.equal((await fetch(base + "/health")).status, 200);
});

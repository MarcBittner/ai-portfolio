import assert from "node:assert/strict";
import { test } from "node:test";
import { buildApp } from "../src/app";
import { check, template } from "../src/brief";
import { SEGMENTS } from "../src/city";
import { evaluate } from "../src/eval";
import { lineDistance } from "../src/geo";
import { toSql } from "../src/query";
import { Store } from "../src/store";

test("detector holds its recall floor on every defect class", () => {
  for (const c of evaluate().classes) {
    assert.ok(c.recall >= 80, `${c.type} recall ${c.recall}`);
    assert.ok(c.precision >= 60, `${c.type} precision ${c.precision}`);
  }
});

test("crossing lines are zero metres apart, parallel lines keep their gap", () => {
  assert.equal(lineDistance({ x: 0, y: 0 }, { x: 10, y: 10 }, { x: 0, y: 10 }, { x: 10, y: 0 }), 0);
  assert.equal(lineDistance({ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 0, y: 5 }, { x: 10, y: 5 }), 5);
});

test("filter values are bound as parameters, never spliced into SQL", () => {
  const { sql, params } = toSql({ minGrade: 4, type: "roots", near: "creek", radiusM: 80 });
  assert.deepEqual(params, ["creek", 80, 4, "roots"]);
  assert.match(sql, /ST_DWithin/);
  assert.doesNotMatch(sql, /roots|creek/);
});

test("a model draft with an invented number or defect is rejected", () => {
  const store = new Store();
  const segment = SEGMENTS.find((s) => store.findingsFor(s.id).some((f) => f.type === "crack") && !store.findingsFor(s.id).some((f) => f.type === "roots"))!;
  const kept = store.findingsFor(segment.id);
  const facts = template(segment, kept);
  assert.equal(check("Repair the crack on this pipe.", facts, kept), null);
  assert.match(check("Excavate 9999 metres.", facts, kept)!, /9999/);
  assert.match(check("Cut out the roots.", facts, kept)!, /roots/);
});

test("work order stays blocked until every label is reviewed, then the waiting run publishes", async () => {
  const app = await buildApp(async () => ({ text: "Send a crew to this pipe.", tier: "free", label: "test model" }));
  const segmentId = SEGMENTS.find((s) => new Store().findingsFor(s.id).length > 1)!.id;
  const run = (await app.inject({ method: "POST", url: "/api/runs", payload: { segmentId, failures: 2 } })).json();
  assert.equal(run.status, "waiting_for_review");
  assert.equal(run.events.filter((e: { result: string }) => e.result === "failed").length, 2);
  assert.equal((await app.inject({ method: "POST", url: `/api/segments/${segmentId}/work-order` })).statusCode, 409);
  const { findings } = (await app.inject(`/api/segments/${segmentId}`)).json();
  for (const f of findings) await app.inject({ method: "POST", url: `/api/findings/${f.id}/review`, payload: { action: "confirm" } });
  assert.equal((await app.inject(`/api/runs/${run.id}`)).json().status, "completed");
  const order = (await app.inject({ method: "POST", url: `/api/segments/${segmentId}/work-order` })).json();
  assert.equal(order.writtenBy, "model");
  await app.close();
});

test("a detector that never recovers fails the run", async () => {
  const app = await buildApp();
  const run = (await app.inject({ method: "POST", url: "/api/runs", payload: { segmentId: SEGMENTS[0].id, failures: 5 } })).json();
  assert.equal(run.status, "failed");
  await app.close();
});

test("the API validates input and publishes an OpenAPI document", async () => {
  const app = await buildApp();
  assert.equal((await app.inject("/api/segments?minGrade=9")).statusCode, 400);
  const spec = (await app.inject("/docs/json")).json();
  assert.ok(spec.paths["/api/segments"]);
  assert.ok(spec.paths["/api/findings/{id}/review"]);
  await app.close();
});

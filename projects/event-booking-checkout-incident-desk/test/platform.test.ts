import assert from "node:assert/strict";
import { test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app";
import { acceptable, draftNote, template } from "../src/note";
import { BOOKING_COUNT, Platform } from "../src/platform";
import { totalCents } from "../src/pricing";

test("release 2.14 always charges whole cents; 2.15 does not for some group totals", () => {
  assert.ok(Number.isInteger(totalCents(12345, 3, "2.14")));
  assert.ok(!Number.isInteger(totalCents(12345, 3, "2.15")));
  assert.equal(totalCents(12345, 2, "2.15"), 24690);
});

test("bad release: the accepted cause is the release, and a provider cause is rejected", () => {
  const p = new Platform();
  const a = p.analysis();
  assert.ok(p.health().successPct < 98);
  assert.equal(a.fix?.id, "rollback");
  assert.equal(a.candidates.find((c) => c.id === "northbank")?.holds, false);
  assert.equal(p.apply("reroute"), false);
});

test("provider timeout: recovery confirms every booking and never charges twice", () => {
  const p = new Platform();
  p.reset("provider-timeout");
  const before = p.health();
  assert.ok(before.paidNotConfirmed > 0);
  assert.equal(p.analysis().cause?.id, "northbank");
  assert.equal(p.apply("reroute"), true);
  const r = p.recover();
  assert.equal(r.alreadyPaid, before.paidNotConfirmed);
  assert.equal(p.health().confirmed, BOOKING_COUNT);
  assert.equal(p.gateway.charges.size, BOOKING_COUNT);
  assert.equal(p.health().doubleCharges, 0);
});

test("retrying on another provider without checking the first one charges some travellers twice", () => {
  const p = new Platform();
  p.reset("provider-timeout");
  const atRisk = p.health().paidNotConfirmed;
  p.apply("reroute");
  p.recover(false);
  assert.equal(p.health().doubleCharges, atRisk);
});

test("the proof fails today and passes with the fix, for both incidents", () => {
  const p = new Platform();
  for (const scenario of ["bad-release", "provider-timeout"] as const) {
    p.reset(scenario);
    assert.deepEqual(p.prove()?.runs.map((r) => r.passed), [false, true], scenario);
  }
});

test("a model note with a wrong number is replaced by the template", async () => {
  const p = new Platform();
  const reply = (content: string) => (async () => new Response(JSON.stringify({ choices: [{ message: { content } }] }))) as typeof fetch;
  assert.equal((await draftNote(p, "http://model", reply("All fine, success is 99%."))).source, "template");
  assert.equal((await draftNote(p, "http://model", reply(template(p)))).source, "model");
  assert.ok(acceptable(template(p), p));
});

test("HTTP: recovery is refused before the fix, then the incident closes", async () => {
  const server = createApp().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (path: string, body: object = {}) => fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.equal((await post("/api/recover")).status, 409);
    assert.equal((await post("/api/reset", { scenario: "nope" })).status, 400);
    assert.equal((await post("/api/fix", { id: "rollback" })).status, 200);
    const done = (await (await post("/api/recover")).json()) as { health: { successPct: number; doubleCharges: number } };
    assert.deepEqual([done.health.successPct, done.health.doubleCharges], [100, 0]);
    const other = await fetch(`${base}/api/state`, { headers: { "x-visit": "someone-else" } });
    assert.equal(((await other.json()) as { release: string }).release, "2.15");
    assert.match(await (await fetch(`${base}/metrics`)).text(), /http_responses_total\{code="4xx"\} 2/);
  } finally {
    server.close();
  }
});

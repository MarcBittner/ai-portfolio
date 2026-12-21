import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { PayoutService, HttpError } from "../src/service.ts";
import { createApp } from "../src/server.ts";

const AVERY = 1;

async function badCanary() {
  const s = await PayoutService.create();
  await s.startCanary(true, 30);
  await s.traffic(AVERY, 10);
  return s;
}

test("defective canary: gate says rollback, rollback moves unpaid payouts, retry pays them once", async () => {
  const s = await badCanary();
  const g = await s.gate();
  assert.equal(g.decision, "rollback");
  assert.equal(g.fail, 3);
  const r = await s.autoRollout();
  assert.equal(r.decision, "rollback");
  assert.equal(s.candidate, null);
  assert.equal(s.stable, "v1");
  s.tick(60);
  assert.deepEqual(await s.dispatch(), { delivered: 3, failed: 0, dead: 0 });
  assert.equal(s.gatewayPaid.size, 10);
  assert.ok((await s.checks()).every((c) => c.ok));
});

test("healthy canary is promoted and a defective one cannot be promoted by hand", async () => {
  const good = await PayoutService.create();
  await good.startCanary(false, 30);
  await good.traffic(AVERY, 10);
  assert.equal((await good.autoRollout()).decision, "promote");
  assert.equal(good.stable, "v2");

  const bad = await badCanary();
  await assert.rejects(bad.promote(), (e: HttpError) => e.status === 409);
});

test("a healthy canary after a rolled-back one starts with a clean record and is promoted", async () => {
  const s = await badCanary();
  await s.autoRollout();
  s.tick(60);
  await s.dispatch();
  await s.startCanary(false, 30);
  assert.equal(s.candidate?.build, "v3");
  await s.traffic(AVERY, 10);
  assert.equal((await s.autoRollout()).decision, "promote");
  assert.equal(s.stable, "v3");
});

test("gate waits until the canary has enough deliveries", async () => {
  const s = await PayoutService.create();
  await s.startCanary(true, 30);
  assert.equal((await s.gate()).decision, "wait");
});

test("burn rate pages once, rollback mitigates, resolve needs an empty queue and gives a postmortem", async () => {
  const s = await badCanary();
  assert.equal(s.incidents.length, 1);
  assert.equal(s.incidents[0].severity, "page");
  await s.dispatch();
  assert.equal(s.incidents.length, 1);
  await s.autoRollout();
  assert.equal(s.incidents[0].status, "mitigated");
  await assert.rejects(s.resolve(), (e: HttpError) => e.status === 409 && /pending/.test(e.message));
  s.tick(60);
  await s.dispatch();
  const { postmortem, incident } = await s.resolve();
  assert.equal(incident.status, "resolved");
  assert.equal(postmortem.lostPayouts, 0);
  assert.equal(postmortem.timeToMitigateSeconds, 0);
  assert.equal((await s.runbook()).steps.every((x) => x.done), true);
});

test("gateway outage pages and recovers without a canary", async () => {
  const s = await PayoutService.create();
  s.setGateway("down");
  await s.traffic(AVERY, 5);
  assert.equal(s.incidents.length, 1);
  s.setGateway("up");
  s.tick(60);
  await s.dispatch();
  assert.equal(s.incidents[0].status, "mitigated");
  await s.resolve();
});

test("a second canary cannot start while one is running; no incident without failures", async () => {
  const s = await PayoutService.create();
  await s.startCanary(false);
  await assert.rejects(s.startCanary(false), (e: HttpError) => e.status === 409);
  await s.traffic(AVERY, 10);
  assert.equal(s.incidents.length, 0);
});

test("http: request id is echoed, metrics page exposes burn rate, release route validates", async () => {
  const server = (await createApp()).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    const r = await fetch(`${base}/health`, { headers: { "x-request-id": "abc-123" } });
    assert.equal(r.headers.get("x-request-id"), "abc-123");
    const forged = await fetch(`${base}/health`, { headers: { "x-request-id": "bad id\twith space" } });
    assert.notEqual(forged.headers.get("x-request-id"), "bad id\twith space");
    await fetch(`${base}/api/accounts`);
    const m = await (await fetch(`${base}/metrics`)).text();
    assert.match(m, /payout_error_budget_burn_rate 0/);
    const bad = await fetch(`${base}/api/release/promote`, { method: "POST", body: "{}" });
    assert.equal(bad.status, 409);
    const logs = await (await fetch(`${base}/api/logs`)).json();
    assert.ok(logs.some((l: any) => l.requestId === "abc-123"));
  } finally {
    server.close();
  }
});

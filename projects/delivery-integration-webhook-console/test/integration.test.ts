import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { createApp } from "../src/app";
import { IntegrationService, signPayload, verifySignature } from "../src/integration";

const ATLAS = "dk_atlas_live_7f3c92";
const MERIDIAN = "dk_meridian_live_41b8d0";
const READONLY = "dk_atlas_readonly_5a10ee";

type Json = Record<string, any>;

async function start(t: { after: (fn: () => void) => void }) {
  const service = new IntegrationService();
  const server = createApp(service);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const call = async (method: string, path: string, body?: unknown, headers: Record<string, string> = {}) => {
    const res = await fetch(base + path, {
      method,
      headers: { "content-type": "application/json", ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    return { status: res.status, headers: res.headers, body: (await res.json()) as Json };
  };
  return { service, call };
}

const deliveryInput = (customerRef = "order-1042") => ({
  customerRef,
  pickup: { address: "400 Market St, San Francisco, CA" },
  dropoff: { address: "88 King St, San Francisco, CA" },
  items: [{ name: "Insulated jacket", quantity: 2 }],
  serviceLevel: "express",
});
const auth = (key = ATLAS) => ({ authorization: `Bearer ${key}` });
const idem = (key = "order-1042-create") => ({ ...auth(), "idempotency-key": key });

test("health and openapi documents are served", async (t) => {
  const { call } = await start(t);
  const health = await call("GET", "/health");
  assert.equal(health.status, 200);
  assert.equal(health.body.status, "ok");
  const doc = await call("GET", "/openapi.json");
  assert.equal(doc.body.openapi, "3.1.0");
  assert.ok(doc.body.paths["/v1/deliveries"].post);
  assert.ok(doc.body.paths["/v1/webhook-events/{id}/replay"].post);
});

test("missing, unknown and read-only keys are refused", async (t) => {
  const { call } = await start(t);
  assert.equal((await call("POST", "/v1/deliveries", deliveryInput(), { "idempotency-key": "k1" })).status, 401);
  assert.equal((await call("POST", "/v1/deliveries", deliveryInput(), { ...auth("nope"), "idempotency-key": "k1" })).status, 401);
  const refused = await call("POST", "/v1/deliveries", deliveryInput(), { ...auth(READONLY), "idempotency-key": "k1" });
  assert.equal(refused.status, 403);
  assert.equal(refused.body.error.code, "forbidden");
  assert.equal((await call("POST", "/v1/deliveries", deliveryInput(), auth())).status, 400);
});

test("same Idempotency-Key and body returns the original delivery once; a different body is refused", async (t) => {
  const { service, call } = await start(t);
  const first = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  assert.equal(first.status, 201);
  assert.equal(first.body.replayed, false);
  const again = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  assert.equal(again.status, 200);
  assert.equal(again.body.replayed, true);
  assert.equal(again.headers.get("idempotency-replayed"), "true");
  assert.equal(again.body.delivery.id, first.body.delivery.id);
  const conflict = await call("POST", "/v1/deliveries", deliveryInput("order-9999"), idem());
  assert.equal(conflict.status, 409);
  assert.equal(conflict.body.error.code, "idempotency_key_reuse");
  assert.equal(service.deliveries.size, 1);
});

test("a delivery of another tenant answers 404", async (t) => {
  const { call } = await start(t);
  const created = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  const id = created.body.delivery.id;
  assert.equal((await call("GET", `/v1/deliveries/${id}`, undefined, auth())).status, 200);
  const other = await call("GET", `/v1/deliveries/${id}`, undefined, auth(MERIDIAN));
  assert.equal(other.status, 404);
  assert.equal((await call("GET", `/v1/deliveries/${id}`, undefined, auth(READONLY))).status, 200);
});

test("webhook events are signed, delivered and verifiable; tampering and stale timestamps are rejected", async (t) => {
  const { service, call } = await start(t);
  const endpoint = await call("POST", "/v1/webhook-endpoints", { url: "https://hooks.atlas-retail.example/deliveries", events: ["delivery.created", "delivery.status_changed"] }, auth());
  assert.equal(endpoint.status, 201);
  assert.match(endpoint.body.secret, /^whsec_[0-9a-f]{32}$/);
  const created = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  const events = await call("GET", "/v1/webhook-events", undefined, auth());
  assert.equal(events.body.events.length, 1);
  const ev = events.body.events[0];
  assert.equal(ev.status, "delivered");
  assert.equal(ev.deliveryId, created.body.delivery.id);
  assert.match(ev.lastSignature, /^t=\d+,v1=[0-9a-f]{64}$/);
  assert.equal(service.receiverLog.length, 1);
  assert.equal(service.receiverLog[0].signatureValid, true);
  assert.equal(service.receiverLog[0].outcome, "accepted");

  const genuine = await call("POST", "/api/verify", { eventId: ev.id });
  assert.equal(genuine.body.ok, true);
  const tampered = await call("POST", "/api/verify", { eventId: ev.id, tamperBody: true });
  assert.equal(tampered.body.ok, false);
  assert.equal(tampered.body.reason, "signature_mismatch");
  await call("POST", "/api/clock/advance", { seconds: 600 });
  const stale = await call("POST", "/api/verify", { eventId: ev.id });
  assert.equal(stale.body.ok, false);
  assert.equal(stale.body.reason, "timestamp_out_of_tolerance");
});

test("signature check accepts only a matching HMAC within tolerance", () => {
  const now = Date.UTC(2026, 11, 20, 17, 0, 0);
  const ts = Math.floor(now / 1000);
  const body = '{"id":"evt_1"}';
  const header = signPayload("whsec_abc", ts, body);
  assert.equal(verifySignature("whsec_abc", body, header, now).reason, "signature_valid");
  assert.equal(verifySignature("whsec_other", body, header, now).reason, "signature_mismatch");
  assert.equal(verifySignature("whsec_abc", body + " ", header, now).reason, "signature_mismatch");
  assert.equal(verifySignature("whsec_abc", body, header, now + 301_000).reason, "timestamp_out_of_tolerance");
  assert.equal(verifySignature("whsec_abc", body, "t=abc", now).reason, "malformed_signature_header");
  assert.equal(verifySignature("whsec_abc", body, "", now).reason, "malformed_signature_header");
});

test("failed deliveries retry on the backoff schedule, dead-letter, then replay to a de-duplicating consumer", async (t) => {
  const { service, call } = await start(t);
  const endpoint = await call("POST", "/v1/webhook-endpoints", { url: "https://hooks.atlas-retail.example/deliveries", events: ["delivery.created"] }, auth());
  const epId = endpoint.body.endpoint.id;
  await call("PATCH", `/v1/webhook-endpoints/${epId}`, { receiverMode: "down" }, auth());
  await call("POST", "/v1/deliveries", deliveryInput(), idem());
  const events = async () => (await call("GET", "/v1/webhook-events", undefined, auth())).body.events as Json[];
  let ev = (await events())[0];
  assert.equal(ev.status, "retrying");
  assert.equal(ev.attempts.length, 1);
  assert.equal(ev.attempts[0].httpStatus, 503);
  assert.equal(ev.nextAttemptAt, new Date(service.clockMs + 30_000).toISOString());

  await call("POST", "/api/clock/advance", { seconds: 29 });
  assert.equal((await events())[0].attempts.length, 1);
  await call("POST", "/api/clock/advance", { seconds: 1 });
  ev = (await events())[0];
  assert.equal(ev.attempts.length, 2);
  assert.equal(ev.nextAttemptAt, new Date(service.clockMs + 120_000).toISOString());

  await call("POST", "/api/clock/advance", { seconds: 120 });
  ev = (await events())[0];
  assert.equal(ev.status, "dead_letter");
  assert.equal(ev.attempts.length, 3);
  assert.equal(ev.nextAttemptAt, null);

  await call("POST", "/api/clock/advance", { seconds: 3600 });
  assert.equal((await events())[0].attempts.length, 3);

  await call("PATCH", `/v1/webhook-endpoints/${epId}`, { receiverMode: "up" }, auth());
  const replayed = await call("POST", `/v1/webhook-events/${ev.id}/replay`, undefined, auth());
  assert.equal(replayed.status, 200);
  assert.equal(replayed.body.event.status, "delivered");
  assert.equal(replayed.body.event.attempts.length, 4);
  assert.equal(replayed.body.event.attempts[3].outcome, "accepted");

  const resend = await call("POST", `/v1/webhook-events/${ev.id}/replay`, undefined, auth());
  assert.equal(resend.body.event.status, "delivered");
  const lastRecord = service.receiverLog[service.receiverLog.length - 1];
  assert.equal(lastRecord.duplicate, true);
  assert.equal(lastRecord.outcome, "duplicate_acknowledged");
});

test("status transitions enforce the lifecycle and emit status_changed events", async (t) => {
  const { call } = await start(t);
  await call("POST", "/v1/webhook-endpoints", { url: "https://hooks.atlas-retail.example/deliveries", events: ["delivery.status_changed"] }, auth());
  const created = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  const id = created.body.delivery.id;
  const skip = await call("POST", `/v1/deliveries/${id}/status`, { status: "delivered" }, auth());
  assert.equal(skip.status, 409);
  assert.equal(skip.body.error.code, "invalid_transition");
  assert.equal((await call("POST", `/v1/deliveries/${id}/status`, { status: "accepted" }, auth())).body.status, "accepted");
  assert.equal((await call("POST", `/v1/deliveries/${id}/status`, { status: "en_route" }, auth())).body.status, "en_route");
  assert.equal((await call("POST", `/v1/deliveries/${id}/status`, { status: "delivered" }, auth())).body.status, "delivered");
  assert.equal((await call("POST", `/v1/deliveries/${id}/status`, { status: "failed" }, auth())).status, 409);
  const events = (await call("GET", "/v1/webhook-events", undefined, auth())).body.events as Json[];
  assert.equal(events.length, 3);
  assert.ok(events.every((e) => e.type === "delivery.status_changed"));
});

test("only subscribed event types and active endpoints receive events", async (t) => {
  const { call } = await start(t);
  await call("POST", "/v1/webhook-endpoints", { url: "https://hooks.atlas-retail.example/deliveries", events: ["delivery.created"] }, auth());
  const created = await call("POST", "/v1/deliveries", deliveryInput(), idem());
  await call("POST", `/v1/deliveries/${created.body.delivery.id}/status`, { status: "accepted" }, auth());
  const events = (await call("GET", "/v1/webhook-events", undefined, auth())).body.events as Json[];
  assert.equal(events.length, 1);
  assert.equal(events[0].type, "delivery.created");
  const bad = await call("POST", "/v1/webhook-endpoints", { url: "http://insecure.example/hook", events: ["delivery.created"] }, auth());
  assert.equal(bad.status, 400);
});

test("the go-live gate opens only after every owner signs off", async (t) => {
  const { call } = await start(t);
  const initial = await call("GET", "/api/demo");
  assert.equal(initial.body.goLiveReady, false);
  assert.equal(initial.body.goLive.length, 10);
  for (const item of initial.body.goLive as Json[]) {
    const signed = await call("POST", "/api/golive/sign", { itemId: item.id, signer: "Dana Reyes" });
    assert.equal(signed.status, 200);
  }
  assert.equal((await call("GET", "/api/demo")).body.goLiveReady, true);
  assert.equal((await call("POST", "/api/golive/sign", { itemId: "nope", signer: "Dana" })).status, 404);
  assert.equal((await call("POST", "/api/golive/sign", { itemId: "scope-auth", signer: " " })).status, 400);
  await call("POST", "/api/golive/reset");
  assert.equal((await call("GET", "/api/demo")).body.goLiveReady, false);
});

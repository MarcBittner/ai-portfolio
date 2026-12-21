import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { createApp } from "../src/app";

test("webhook needs an idempotency key; a repeat is acknowledged, not re-queued", async () => {
  const server = createApp().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    const body = JSON.stringify({ id: "SO-9", carrier: "steady", hsCode: "6109.10", destination: "DE", valueUsd: 1 });
    const h = { "content-type": "application/json", "x-session": "t1" };
    assert.equal((await fetch(`${base}/api/webhooks/orders`, { method: "POST", headers: h, body })).status, 400);
    const first = await fetch(`${base}/api/webhooks/orders`, { method: "POST", headers: { ...h, "idempotency-key": "k" }, body });
    const second = await fetch(`${base}/api/webhooks/orders`, { method: "POST", headers: { ...h, "idempotency-key": "k" }, body });
    assert.equal(first.status, 202);
    assert.equal(second.status, 200);
    assert.equal(((await second.json()) as { duplicate: boolean }).duplicate, true);
    const state = (await (await fetch(`${base}/api/state`, { headers: h })).json()) as { jobs: unknown[] };
    assert.equal(state.jobs.length, 1);
  } finally {
    server.close();
  }
});

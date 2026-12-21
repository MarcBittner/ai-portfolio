import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

const server = createApp();
let base = "";
before(async () => { await new Promise<void>((ok) => server.listen(0, ok)); base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`; });
after(() => { server.close(); });

test("health and page", async () => {
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.match(await (await fetch(`${base}/`)).text(), /Consent-gated/);
});

test("send needs an idempotency key and a known tenant", async () => {
  const post = (h: Record<string, string>, b: unknown) => fetch(`${base}/api/send`, { method: "POST", headers: { "content-type": "application/json", ...h }, body: JSON.stringify(b) });
  assert.equal((await post({}, { tenant: "acme", id: "acme-p2" })).status, 400);
  assert.equal((await post({ "idempotency-key": "1" }, { tenant: "evil", id: "acme-p2" })).status, 400);
  assert.equal((await post({ "idempotency-key": "2" }, { tenant: "acme", id: "acme-p2" })).status, 202);
});

test("review reflects the audit log", async () => {
  const r = await (await fetch(`${base}/api/review`)).json() as { timeline: unknown[] };
  assert.ok(r.timeline.length >= 1);
});

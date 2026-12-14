import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { createApp } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => {
  server.closeAllConnections();
  server.close();
});

async function call(session: string, path: string, source?: string) {
  const r = await fetch(`${base}${path}`, {
    method: source ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": session },
    body: source ? JSON.stringify({ source }) : undefined,
  });
  return { status: r.status, body: (await r.json()) as any };
}

const find = (body: any, id: string) => body.sources.find((s: { id: string }) => s.id === id);

test("health and page", async () => {
  assert.equal((await (await fetch(`${base}/health`)).json()).ok, true);
  assert.match(await (await fetch(`${base}/`)).text(), /Fraud signal collectors/);
});

test("guided path: change, hold, propose, approve, replay", async () => {
  const s = "walk";
  let st = (await call(s, "/api/state")).body;
  assert.equal(st.sources.length, 4);
  assert.equal(find(st, "ad-library").signals, 5);
  assert.equal((await call(s, "/api/change", "ad-library")).status, 200);
  const held = (await call(s, "/api/collect", "ad-library")).body;
  assert.equal(find(held, "ad-library").status, "held");
  assert.equal(find(held, "ad-library").signals, 5);
  const prop = (await call(s, "/api/investigate", "ad-library")).body;
  assert.equal(find(prop, "ad-library").status, "proposed");
  assert.equal(find(prop, "ad-library").proposal.verdict.ok, true);
  const done = (await call(s, "/api/approve", "ad-library")).body;
  assert.equal(find(done, "ad-library").status, "healthy");
  assert.equal(find(done, "ad-library").signals, 10);
  assert.equal(find(done, "ad-library").extractor, 2);
  const actions = done.audit.map((a: { action: string }) => a.action);
  assert.deepEqual(actions, ["baseline", "changed", "batch held", "repair proposed", "repair approved"]);
});

test("quiet unit change is held and repaired", async () => {
  const s = "quiet";
  await call(s, "/api/change", "brand-api");
  const held = (await call(s, "/api/collect", "brand-api")).body;
  assert.match(find(held, "brand-api").failures[0], /median moved/);
  const prop = (await call(s, "/api/investigate", "brand-api")).body;
  assert.equal(find(prop, "brand-api").proposal.spec.fields.price.scale, 0.01);
  const done = (await call(s, "/api/approve", "brand-api")).body;
  assert.equal(find(done, "brand-api").signals, 8);
});

test("refusals and isolation between sessions", async () => {
  assert.equal((await call("a", "/api/investigate", "ad-library")).status, 409);
  assert.equal((await call("a", "/api/approve", "ad-library")).status, 409);
  assert.equal((await call("a", "/api/change", "nope")).status, 409);
  await call("a", "/api/change", "clone-shops");
  assert.equal((await call("a", "/api/change", "clone-shops")).status, 409);
  assert.equal(find((await call("b", "/api/state")).body, "clone-shops").pageVersion, 1);
});

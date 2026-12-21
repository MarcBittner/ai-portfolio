import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { createApp } from "../src/server.js";

let server, base;
before(async () => {
  server = createApp();
  await new Promise((r) => server.listen(0, r));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

const call = async (method, path, { user, body, headers } = {}) => {
  const h = { "content-type": "application/json", ...headers };
  if (user) h.authorization = `Bearer ${(await (await fetch(`${base}/api/token`, { method: "POST", body: JSON.stringify({ user }) })).json()).token}`;
  const res = await fetch(base + path, { method, headers: h, body: body ? JSON.stringify(body) : undefined });
  return { status: res.status, data: await res.json(), headers: res.headers };
};

test("health and static page need no token", async () => {
  assert.equal((await fetch(`${base}/health`)).status, 200);
  assert.match(await (await fetch(`${base}/`)).text(), /kit-table/);
});

test("requests need a valid bearer token", async () => {
  assert.equal((await call("GET", "/api/requests")).status, 401);
  const bad = await call("GET", "/api/requests", { headers: { authorization: "Bearer a.b.c" } });
  assert.equal(bad.status, 401);
});

test("list paginates and filters", async () => {
  const all = await call("GET", "/api/requests?size=2&page=2", { user: "ana" });
  assert.equal(all.data.items.length, 2);
  assert.equal(all.data.total, 4);
  const q = await call("GET", "/api/requests?q=sso", { user: "ana" });
  assert.equal(q.data.total, 1);
});

test("create validates fields and replays idempotent retries", async () => {
  const bad = await call("POST", "/api/requests", { user: "ana", body: { title: "x" } });
  assert.equal(bad.status, 422);
  assert.match(bad.data.fields[0], /title/);
  const h = { "idempotency-key": "k-1" };
  const a = await call("POST", "/api/requests", { user: "ana", body: { title: "Fix the export" }, headers: h });
  const b = await call("POST", "/api/requests", { user: "ana", body: { title: "Fix the export" }, headers: h });
  assert.equal(a.status, 201);
  assert.equal(b.status, 200);
  assert.equal(a.data.id, b.data.id);
  assert.equal(b.headers.get("idempotent-replay"), "true");
});

test("requesters cannot change status; security flag needs a security reviewer", async () => {
  const sso = (await call("GET", "/api/requests?q=sso", { user: "ana" })).data.items[0].id;
  assert.equal((await call("PATCH", `/api/requests/${sso}`, { user: "ana", body: { status: "in_review" } })).status, 403);
  assert.equal((await call("PATCH", `/api/requests/${sso}`, { user: "raj", body: { status: "in_review" } })).status, 200);
  const eng = await call("PATCH", `/api/requests/${sso}`, { user: "raj", body: { status: "approved" } });
  assert.equal(eng.status, 403);
  assert.match(eng.data.error, /security/);
  const sec = await call("PATCH", `/api/requests/${sso}`, { user: "mei", body: { status: "approved" } });
  assert.equal(sec.data.status, "approved");
  assert.equal(sec.data.history.at(-1).by, "mei");
});

test("illegal transition is a 409", async () => {
  const id = (await call("GET", "/api/requests?q=picker", { user: "ana" })).data.items[0].id;
  assert.equal((await call("PATCH", `/api/requests/${id}`, { user: "raj", body: { status: "done" } })).status, 409);
});

test("malformed JSON is a 400, unknown route a 404", async () => {
  const t = (await (await fetch(`${base}/api/token`, { method: "POST", body: JSON.stringify({ user: "raj" }) })).json()).token;
  const res = await fetch(`${base}/api/requests`, { method: "POST", headers: { authorization: `Bearer ${t}` }, body: "{nope" });
  assert.equal(res.status, 400);
  assert.equal((await call("GET", "/api/nothing", { user: "raj" })).status, 404);
});

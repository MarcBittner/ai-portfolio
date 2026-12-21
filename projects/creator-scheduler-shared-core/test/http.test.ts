import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

let server: Awaited<ReturnType<typeof createApp>>;
let base = "";
before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const login = async (user: string, variant?: string) => (await (await fetch(base + "/api/login", { method: "POST", body: JSON.stringify({ user, variant }) })).json()).token as string;
const gql = async (token: string | null, query: string, client = "web") =>
  (await fetch(base + "/graphql", { method: "POST", headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), "x-client": client }, body: JSON.stringify({ query }) })).json();
const SCHEDULE = `mutation { schedulePost(workspaceId:"fern", channel:"instagram", body:"hi", inMinutes:1) { id status } }`;

test("GraphQL: web and mobile get the same decision, with the reason as an error code", async () => {
  const cleo = await login("cleo");
  const web = await gql(cleo, SCHEDULE, "web");
  const mob = await gql(cleo, SCHEDULE, "mobile");
  assert.equal(web.errors[0].extensions.code, "ROLE_TOO_LOW");
  assert.equal(mob.errors[0].extensions.code, "ROLE_TOO_LOW");
  const audit = (await (await fetch(base + "/api/state")).json()).audit;
  assert.deepEqual(audit.slice(0, 2).map((a: any) => a.client), ["mobile", "web"]);
});

test("GraphQL: no token, expired token and tampered token are all UNAUTHENTICATED", async () => {
  for (const t of [null, await login("ana", "expired"), await login("ana", "tampered")]) {
    assert.equal((await gql(t, SCHEDULE)).errors[0].extensions.code, "UNAUTHENTICATED");
  }
});

test("GraphQL: an editor schedules, and the resolver returns the stored row", async () => {
  const out = await gql(await login("ben"), SCHEDULE);
  assert.equal(out.data.schedulePost.status, "scheduled");
  const list = await gql(await login("ana"), `{ posts(workspaceId:"fern") { id status } }`);
  assert.equal(list.data.posts.length, 1);
  await fetch(base + "/api/reset", { method: "POST" });
});

test("unknown login and oversized body are rejected", async () => {
  assert.equal((await fetch(base + "/api/login", { method: "POST", body: JSON.stringify({ user: "nobody" }) })).status, 404);
  assert.equal((await fetch(base + "/graphql", { method: "POST", body: "x".repeat(20_000) })).status, 413);
});

test("a quiet read is still enforced but leaves no audit row", async () => {
  await fetch(base + "/api/reset", { method: "POST" });
  const before = (await (await fetch(base + "/api/state")).json()).audit.length;
  const q = { query: '{ posts(workspaceId:"fern") { id } }' };
  const ok = await (await fetch(base + "/graphql", { method: "POST", headers: { authorization: `Bearer ${await login("ana")}`, "x-quiet": "1" }, body: JSON.stringify(q) })).json();
  const no = await (await fetch(base + "/graphql", { method: "POST", headers: { authorization: `Bearer ${await login("dev")}`, "x-quiet": "1" }, body: JSON.stringify(q) })).json();
  assert.equal(ok.data.posts.length, 0);
  assert.equal(no.errors[0].extensions.code, "NOT_MEMBER");
  assert.equal((await (await fetch(base + "/api/state")).json()).audit.length, before);
});

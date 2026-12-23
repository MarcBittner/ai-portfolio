import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import pg from "pg";
import { answer, parseCall } from "../src/server/ask.js";
import { server } from "../src/server/server.js";
import { Store } from "../src/server/store.js";

const url = process.env.DATABASE_URL;
const skip = url ? false : "DATABASE_URL not set";
let store: Store;
let http: ReturnType<typeof server>;
let base = "";

before(async () => {
  if (!url) return;
  store = new Store(new pg.Pool({ connectionString: url }));
  await store.init();
  await store.reset();
  http = server(store, "web-dist", null);
  await new Promise<void>((done) => http.listen(0, done));
  base = `http://127.0.0.1:${(http.address() as AddressInfo).port}`;
});
after(async () => {
  http?.close();
  await store?.pool.end();
});

const post = async (path: string, body: unknown = {}) => {
  const res = await fetch(base + path, { method: "POST", body: JSON.stringify(body) });
  return { status: res.status, data: (await res.json()) as any };
};
const find = (data: any, id: string) => data.apps.find((a: any) => a.id === id);

test("fix, sign off and deploy an app, with the trail recorded", { skip }, async () => {
  assert.equal((await post("/api/apps/payouts/deploy")).status, 409);
  let data: any;
  for (const path of ["api/payouts.ts", "db/schema.sql", "components/Admin.tsx", "package.json"]) data = (await post("/api/apps/payouts/fix", { path })).data;
  assert.equal(find(data, "payouts").stage, "Waiting for sign-off");
  await post("/api/apps/payouts/signoff", { reviewer: "Priya (Information Systems)" });
  data = (await post("/api/apps/payouts/deploy")).data;
  assert.equal(find(data, "payouts").stage, "Live");
  assert.match(data.log[0].action, /removed unused secrets: CHAT_ADMIN_TOKEN/);
  await assert.rejects(store.pool.query("delete from audit_log"), /append-only/);
});

test("the weekly scan dates a new finding on a live app", { skip }, async () => {
  const before = (await post("/api/reset")).data;
  assert.equal(find(before, "callsheets").liveFindings[0].overdue, true);
  assert.equal(find(before, "clips").liveFindings.length, 0);
  const after = (await post("/api/scan")).data;
  assert.equal(find(after, "clips").liveFindings[0].severity, "critical");
  assert.equal(find(after, "clips").liveFindings[0].overdue, false);
});

test("questions are answered from records", { skip }, async () => {
  const { data } = await post("/api/ask", { question: "Who can read the payroll key?" });
  assert.equal(data.lookup, "secret_access(payroll)");
  assert.match(data.lines[0], /Shoot Schedule Helper/);
});

test("a model's wording of a secret still finds it", () => {
  const apps = [{ id: "a", name: "A", builder: "b", stage: "Live", blocking: 0, secrets: ["PAYROLL_API_KEY", "DB_KEY"], live: true, liveFindings: [] }];
  assert.deepEqual(answer({ tool: "secret_access", arg: "payroll key" }, apps), ["A (live) holds PAYROLL_API_KEY."]);
});

test("a model reply outside the allowed lookups is ignored", () => {
  assert.equal(parseCall('{"tool":"deploy","arg":"payouts"}'), null);
  assert.equal(parseCall("sure, I deployed it"), null);
});

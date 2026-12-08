import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createApp } from "../src/api.ts";
import { testDocs, trainRows } from "../src/data.ts";
import { evaluate, train } from "../src/ml.ts";
import { SAMPLES } from "../src/samples.ts";
import { memoryStore, mongoStore } from "../src/store.ts";

const model = train(trainRows(), 4);
// MONGODB_TEST_URI runs the same flow against a real MongoDB
const store = process.env.MONGODB_TEST_URI ? await mongoStore(process.env.MONGODB_TEST_URI) : memoryStore();
const app = createApp({ model, bank: trainRows(), report: evaluate(testDocs().slice(0, 3), model), store, chat: async () => ({ text: "", tier: "offline", label: "stub" }) });
const server = app.listen(0);
const url = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
after(async () => { server.close(); await store.close(); });

const gql = async (query: string, variables: object = {}) =>
  (await fetch(`${url}/graphql`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) })).json() as Promise<any>;

test("health", async () => assert.equal((await fetch(`${url}/health`)).status, 200));

test("review, draft, gate, approve, send", async () => {
  const r = (await gql(`mutation($t: String!) { review(text: $t) { id findings { id category } } }`, { t: SAMPLES[0].text })).data.review;
  const f = r.findings[0].id;
  const send = async () => (await gql(`mutation($r: ID!) { send(reviewId: $r) { sent message } }`, { r: r.id })).data.send;
  assert.equal((await send()).sent, false);
  await gql(`mutation($r: ID!, $f: ID!) { draft(reviewId: $r, findingId: $f) { text } }`, { r: r.id, f });
  assert.match((await send()).message, /need a person/);
  await gql(`mutation($r: ID!, $f: ID!) { decide(reviewId: $r, findingId: $f, approve: true) { audit { n } } }`, { r: r.id, f });
  assert.equal((await send()).sent, true);
  const s = (await gql(`query($r: ID!) { session(reviewId: $r) { audit { action } } }`, { r: r.id })).data.session;
  assert.equal(s.audit.length, 6);
});

test("aliased fan-out and unknown reviews are refused", async () => {
  const many = await gql(`{ a: store b: store c: store d: store }`);
  assert.match(many.errors[0].message, /Too many/);
  assert.match((await gql(`{ session(reviewId: "nope") { audit { n } } }`)).errors[0].message, /expired or unknown/);
});

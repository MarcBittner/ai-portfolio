import assert from "node:assert/strict";
import { test } from "node:test";
import { Desk } from "../src/desk.js";
import { server } from "../src/server.js";

test("the API says which kind of failure happened", async () => {
  const desk = new Desk(":memory:");
  await desk.reset();
  const app = server(desk);
  const send = (cents: number, key?: string) => app.inject({
    method: "POST", url: "/api/transfers",
    headers: key ? { "idempotency-key": key } : {},
    payload: { recipient: "Parts supplier, Mexico", cents, behaviour: "timeout_paid" },
  });

  const timedOut = await send(5000, "api-test-0001");
  assert.equal(timedOut.statusCode, 424);
  const act = (action: string) => app.inject({
    method: "POST", url: `/api/transfers/${timedOut.json().id}/actions`, payload: { action },
  });
  const early = await act("reroute");
  assert.equal(early.statusCode, 409);
  assert.match(early.json().error, /pay the bank twice/);
  assert.equal(early.json().transfer.status, "unknown");
  assert.equal((await act("check")).json().status, "completed");
  assert.equal((await send(5000)).statusCode, 422);
  assert.equal((await send(-1, "api-test-0002")).statusCode, 422);
  assert.equal((await app.inject("/api/transfers/TR-9")).statusCode, 404);
  assert.equal((await app.inject("/health")).statusCode, 200);
});

const open = async (app: ReturnType<typeof server>, visit = "new") =>
  (await app.inject({ url: "/api/transfers", headers: { "x-visit": visit } })).json();
const press = (app: ReturnType<typeof server>, visit: string, id: string, action: string) =>
  app.inject({ method: "POST", url: `/api/transfers/${id}/actions`, headers: { "x-visit": visit }, payload: { action } });

test("two visitors do not see or change each other's transfers", async () => {
  const app = server(new Desk(":memory:"));
  const one = await open(app);
  const two = await open(app);
  assert.notEqual(one.visit, two.visit);
  assert.equal((await press(app, one.visit, "TR-1001", "check")).json().status, "rejected");
  assert.equal((await open(app, one.visit)).transfers[0].status, "rejected");
  assert.equal((await open(app, two.visit)).transfers[0].status, "unknown");
});

test("a button pressed after a server restart does nothing and says so", async () => {
  const app = server(new Desk(":memory:"));
  const lost = await press(app, "visit-from-before", "TR-1001", "check");
  assert.equal(lost.statusCode, 410);
  assert.match(lost.json().error, /Nothing was done/);
  const again = await open(app, "visit-from-before");
  assert.equal(again.transfers[0].status, "unknown");
});

test("old visits are dropped, so many visitors cannot fill the memory", async () => {
  const app = server(new Desk(":memory:"));
  const first = await open(app);
  for (let i = 0; i < 100; i++) await open(app);
  assert.equal((await press(app, first.visit, "TR-1001", "check")).statusCode, 410);
});

test("wrong input is answered in words a person can act on", async () => {
  const app = server(new Desk(":memory:"));
  const send = (payload: object) => app.inject({
    method: "POST", url: "/api/transfers", headers: { "idempotency-key": "words-0001" }, payload,
  });
  const good = { recipient: "Parts supplier, Mexico", cents: 5000, behaviour: "pays" };
  for (const cents of [0, -1, 1.5, 1e15, null, "x"]) {
    const res = await send({ ...good, cents });
    assert.equal(res.statusCode, 422);
    assert.equal(res.json().error, "Enter an amount from $1.00 to $10,000,000.00.");
  }
  assert.equal((await send({ ...good, recipient: "x".repeat(2000) })).json().error, "Choose a recipient from the list.");
  const lost = await app.inject({ url: "/nowhere", headers: { accept: "text/html" } });
  assert.equal(lost.statusCode, 404);
  assert.match(lost.body, /href="\/"/);
});

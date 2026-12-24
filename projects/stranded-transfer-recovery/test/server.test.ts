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

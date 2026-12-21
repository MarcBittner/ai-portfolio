import { test, after } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { server } from "../src/server.ts";

server.listen(0);
after(() => server.close());
const base = () => `http://127.0.0.1:${(server.address() as AddressInfo).port}`;

test("health and idempotent create over HTTP", async () => {
  assert.equal((await fetch(base() + "/health")).status, 200);
  const post = () =>
    fetch(base() + "/api/authorizations", {
      method: "POST",
      headers: { "idempotency-key": "t1", "content-type": "application/json" },
      body: JSON.stringify({ memberName: "A B", plan: "commercial", condition: "hypertension", meals: 14 }),
    });
  assert.equal((await post()).status, 201);
  assert.equal((await post()).status, 200);
  const none = await fetch(base() + "/api/authorizations", { method: "POST", body: "{}" });
  assert.equal(none.status, 400);
});

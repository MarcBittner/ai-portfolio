import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { handle } from "../src/server";
import { SAMPLES } from "../src/data";

async function withServer(fn: (base: string) => Promise<void>) {
  const s = createServer(handle);
  await new Promise<void>((r) => s.listen(0, r));
  const port = (s.address() as { port: number }).port;
  try { await fn(`http://127.0.0.1:${port}`); } finally { s.close(); }
}
const post = (base: string, path: string, body: unknown, sid = "t1") =>
  fetch(base + path, { method: "POST", headers: { "content-type": "application/json", "x-session": sid }, body: JSON.stringify(body) }).then((r) => r.json() as Promise<any>);

test("health, scope, graphql, session isolation", async () => {
  await withServer(async (base) => {
    assert.equal((await fetch(base + "/health")).status, 200);
    const s = await post(base, "/api/scope", { ask: SAMPLES[0].ask, useModel: false });
    assert.equal(s.rules.length, 2);
    assert.equal(s.outcomes.filter((o: { status: string }) => o.status === "on hold").length, 3);
    const g = await post(base, "/api/graphql", { query: '{ orders(status: "on hold") { id } }' });
    assert.equal(g.data.orders.length, 3);
    const other = await post(base, "/api/graphql", { query: '{ orders(status: "on hold") { id } }' }, "t2");
    assert.equal(other.data.orders.length, 0);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
  });
});

test("empty ask is a 400", async () => {
  await withServer(async (base) => {
    const r = await fetch(base + "/api/scope", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ask: " " }) });
    assert.equal(r.status, 400);
  });
});

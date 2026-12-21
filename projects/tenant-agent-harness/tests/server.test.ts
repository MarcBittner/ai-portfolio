import assert from "node:assert/strict";
import { createServer, Server } from "node:http";
import { test, before, after } from "node:test";
import { handle } from "../src/server";

let server: Server;
let base = "";
before(async () => {
  server = createServer(handle);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
});
after(() => server.close());

test("health and meta answer", async () => {
  assert.equal((await fetch(base + "/health")).status, 200);
  const m = (await (await fetch(base + "/api/meta")).json()) as { scenarios: unknown[]; people: unknown[] };
  assert.equal(m.scenarios.length, 3);
  assert.equal(m.people.length, 4);
});

test("run endpoint returns a trace and rejects unknown input with 400", async () => {
  const post = (b: unknown) => fetch(base + "/api/run", { method: "POST", body: JSON.stringify(b) });
  const ok = await post({ person: "ana-analyst", scenario: "crosstenant", mode: "saas" });
  assert.equal(ok.status, 200);
  assert.ok(((await ok.json()) as { spans: unknown[] }).spans.length > 0);
  assert.equal((await post({ person: "nobody", scenario: "x" })).status, 400);
});

test("static path traversal is refused", async () => {
  assert.equal((await fetch(base + "/..%2f..%2fpackage.json")).status, 404);
});

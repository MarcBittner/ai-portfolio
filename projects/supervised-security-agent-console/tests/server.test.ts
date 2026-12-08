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

const call = async (path: string, body?: unknown) => {
  const r = await fetch(base + path, { method: body === undefined ? "GET" : "POST", headers: { "x-session": "t1", "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, json: (await r.json()) as Record<string, unknown> };
};

test("health answers 200", async () => {
  assert.equal((await call("/health")).status, 200);
});

test("start pauses at the first active probe, approve-all finishes", async () => {
  const s = await call("/api/run/start", { useModel: false });
  assert.equal(s.status, 200);
  assert.ok(s.json.pending);
  assert.equal(s.json.done, false);
  const d = await call("/api/run/decide", { approve: true, all: true, useModel: false });
  assert.equal(d.json.done, true);
  assert.equal((d.json.findings as unknown[]).length, 10);
});

test("a finding comes back with a fix and a labelled explanation", async () => {
  const f = await call("/api/finding", { id: "wildcard-iam:ci-deploy", useModel: false });
  assert.equal(f.status, 200);
  assert.equal((f.json.why as { source: string }).source, "template");
  assert.ok((f.json.fix as { steps: string[] }).steps.length > 0);
});

test("unknown finding and unknown route are errors", async () => {
  assert.equal((await call("/api/finding", { id: "nope" })).status, 400);
  assert.equal((await call("/api/nope")).status, 404);
});

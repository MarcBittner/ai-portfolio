import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { app } from "../src/server.js";

const server = app();
let base = "";
before(async () => {
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = (path: string, body: string) => fetch(base + path, { method: "POST", body });

test("health, seed and plan round trip", async () => {
  assert.equal((await fetch(`${base}/health`)).status, 200);
  const board = await (await fetch(`${base}/api/seed`)).json();
  const res = await post("/api/plan", JSON.stringify({ board }));
  assert.equal(res.status, 200);
  assert.equal(((await res.json()) as { order: unknown[] }).order.length, 6);
});

test("bad input is a 400 and paths stay inside the web root", async () => {
  assert.equal((await post("/api/plan", "nope")).status, 400);
  assert.equal((await post("/api/plan", "{}")).status, 400);
  assert.equal((await post("/api/classify", JSON.stringify({ text: "" }))).status, 400);
  assert.equal((await fetch(`${base}/..%2fsrc%2fserver.js`)).status, 404);
});

import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

test("server walks a scenario end to end offline", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  const post = async (path: string, body: object) => (await fetch(base + path, { method: "POST", headers: { "x-session": "t" }, body: JSON.stringify(body) })).json() as Promise<any>;
  try {
    assert.equal(((await (await fetch(base + "/health")).json()) as { ok: boolean }).ok, true);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    const run = await post("/api/run", { scenario: "flash-sale-rate-limit", useModel: false });
    assert.equal(run.findings[0].kind, "stale_push");
    assert.ok(run.drift > 0);
    const ex = await post("/api/explain", { id: run.findings[0].id, useModel: false });
    assert.equal(ex.by, "template");
    const done = await post("/api/decide", { id: run.findings[0].id, approve: true });
    assert.equal(done.drift, 0);
    assert.equal(done.findings[0].status, "resolved");
  } finally {
    s.close();
  }
});

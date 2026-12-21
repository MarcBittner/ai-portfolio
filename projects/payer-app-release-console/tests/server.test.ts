import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

test("api walk: review, gap, halted deploy, rollback", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  const call = async (path: string, body?: unknown) => {
    const r = await fetch(base + path, { method: body === undefined ? "GET" : "POST", headers: { "x-session": "t" }, body: body === undefined ? undefined : JSON.stringify(body) });
    return { status: r.status, json: (await r.json()) as any };
  };
  try {
    assert.equal((await call("/health")).json.ok, true);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    assert.equal((await call("/api/review", { claimId: "C-1001", decision: "uphold" })).status, 400);
    assert.equal((await call("/api/review", { claimId: "C-1002", decision: "uphold" })).json.summary.recoverable, 140);
    assert.equal((await call("/api/platform/query", { dataset: "claims.line", fields: ["networkStatus"] })).json.gap.id, 1);
    assert.equal((await call("/api/deploy/rollback", {})).status, 409);
    await call("/api/deploy", { version: "v1.5.0" });
    await call("/api/deploy/advance", {});
    assert.equal((await call("/api/deploy/advance", {})).json.status, "halted");
    assert.equal((await call("/api/deploy/rollback", {})).json.status, "rolled-back");
    assert.equal((await call("/api/state")).json.live, "v1.4.0");
  } finally { s.close(); }
});

import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { handle } from "../src/server";

async function withServer(fn: (base: string) => Promise<void>) {
  const s = createServer(handle);
  await new Promise<void>((r) => s.listen(0, r));
  const port = (s.address() as { port: number }).port;
  try { await fn(`http://127.0.0.1:${port}`); } finally { s.close(); }
}
const post = (base: string, path: string, body: unknown) =>
  fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then((r) => r.json() as Promise<any>);

test("health, scope, ship, review and eval work offline", async () => {
  await withServer(async (base) => {
    assert.equal((await fetch(base + "/health")).status, 200);
    assert.equal((await fetch(base + "/")).status, 200);
    const s = await post(base, "/api/scope", { ask: "make it faster", useModel: false });
    assert.equal(s.missing.length, 5);
    assert.equal((await post(base, "/api/scope", { ask: "  " })).error, "empty ask");
    const sh = await post(base, "/api/ship", { equipment: "flatbed", target: 10, useModel: false });
    assert.equal(sh.report.met, false);
    assert.equal(sh.note.source, "code");
    const rv = await post(base, "/api/review", { id: "assign-consumer", useModel: false });
    assert.equal(rv.flags.length, 3);
    assert.equal((await post(base, "/api/review", { id: "assign-fixed", useModel: false })).clean, true);
    assert.equal((await (await fetch(base + "/api/eval")).json() as any).pass, true);
  });
});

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
const post = (base: string, path: string, body: unknown) =>
  fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then((r) => r.json() as Promise<any>);

test("health, state, call, reliability, graphql and eval work offline", async () => {
  await withServer(async (base) => {
    assert.equal((await fetch(base + "/health")).status, 200);
    assert.equal((await fetch(base + "/")).status, 200);
    const st = await (await fetch(base + "/api/state")).json() as any;
    assert.equal(st.samples.length, SAMPLES.length);
    const c = await post(base, "/api/calls", { callId: "t1", transcript: SAMPLES[0].transcript, down: ["rides-a", "nope"], useModel: false });
    assert.equal(c.status, "assigned");
    assert.equal(c.dispatch.provider, "rides-b");
    assert.equal((await post(base, "/api/calls", { transcript: "  " })).error, "empty transcript");
    const r = await post(base, "/api/reliability", { useModel: false });
    assert.equal(r.meets, true);
    assert.equal(r.note.source, "code");
    const g = await post(base, "/graphql", { query: "{ calls { callId status } }" });
    assert.ok(g.data.calls.some((x: any) => x.callId === "t1"));
    assert.equal((await (await fetch(base + "/api/eval")).json() as any).pass, true);
    assert.equal((await fetch(base + "/..%2fpackage.json")).status, 404);
  });
});

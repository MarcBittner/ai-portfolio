import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

const call = async (base: string, path: string, body?: unknown, session = "t") => {
  const r = await fetch(base + path, { method: body ? "POST" : "GET", headers: { "x-session": session }, body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, json: (await r.json()) as any };
};

test("review, outage, resume, replay and the Rev A to Rev B comparison over HTTP", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  try {
    assert.equal((await call(base, "/health")).json.ok, true);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    assert.equal((await call(base, "/api/state")).json.revisions.length, 2);
    assert.equal((await call(base, "/api/review", { revision: "Z" })).status, 400);

    const down = (await call(base, "/api/review", { revision: "A", down: "egress" })).json;
    assert.equal(down.result.status, "INCOMPLETE");
    assert.equal(down.diff, null);
    const healed = (await call(base, "/api/review", { revision: "A", mode: "resume" })).json;
    assert.equal(healed.result.status, "CORRECTIONS REQUIRED");
    assert.equal(healed.result.findings.length, 9);
    assert.deepEqual(healed.result.events.filter((e: any) => e.status === "ok").map((e: any) => e.key), ["agent:egress"]);
    const replay = (await call(base, "/api/review", { revision: "A", mode: "resume" })).json;
    assert.ok(replay.result.events.every((e: any) => e.status === "cached"));

    const b = (await call(base, "/api/review", { revision: "B", flaky: true })).json;
    assert.equal(b.result.findings.length, 3);
    assert.ok(b.result.events.some((e: any) => e.status === "retry"));
    assert.equal(b.diff.resolved.length, 7);

    const other = (await call(base, "/api/review", { revision: "B" }, "someone-else")).json;
    assert.equal(other.diff, null);
    assert.equal((await call(base, "/api/eval")).json.passed, (await call(base, "/api/eval")).json.cases);
  } finally { s.close(); }
});

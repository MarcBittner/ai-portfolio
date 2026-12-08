import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

test("server: health, page, rules, capacity, gate, eval", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  const post = async (path: string, body: unknown) => (await (await fetch(base + path, { method: "POST", body: JSON.stringify(body) })).json()) as any;
  try {
    assert.equal(((await (await fetch(base + "/health")).json()) as { ok: boolean }).ok, true);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    const st = (await (await fetch(base + "/api/state")).json()) as any;
    assert.equal(st.scenarios.length, 4);
    assert.equal(st.spikes.length, 3);
    const t = await post("/api/rules/test", { scenario: "leaderboard" });
    assert.equal(t.failing, 2);
    const p = await post("/api/rules/propose", { scenario: "leaderboard", useModel: false });
    assert.equal(p.pass, true);
    assert.equal(p.source.by, "code");
    const c = await post("/api/capacity", { spike: "album-presave", useModel: false });
    assert.equal(c.verdict.pass, true);
    const g = await post("/api/gate", { scenario: "leaderboard", spike: "album-presave", fixes: p.chosen, plan: c.plan });
    assert.equal(g.go, true);
    const g2 = await post("/api/gate", { scenario: "leaderboard", spike: "album-presave", fixes: [], plan: c.plan });
    assert.equal(g2.go, false);
    assert.equal((await post("/api/rules/test", { scenario: "nope" })).error, "unknown scenario");
    const ev = (await (await fetch(base + "/api/eval")).json()) as any;
    assert.equal(ev.passed, ev.total);
  } finally {
    s.close();
  }
});

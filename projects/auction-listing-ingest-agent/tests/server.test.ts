import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

test("server serves health, state and the page", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  try {
    assert.equal(((await (await fetch(base + "/health")).json()) as { ok: boolean }).ok, true);
    const st = (await (await fetch(base + "/api/state", { headers: { "x-session": "t" } })).json()) as any;
    assert.equal(st.feeds.length, 3);
    assert.ok(st.catalog.length >= 14);
    const page = await fetch(base + "/");
    assert.equal(page.status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    const rec = (await (await fetch(base + "/api/receive", { method: "POST", headers: { "x-session": "t" }, body: JSON.stringify({ scenario: "a-nested-price" }) })).json()) as any;
    assert.equal(rec.report.verdict, "broken");
    const heal = (await (await fetch(base + "/api/heal", { method: "POST", headers: { "x-session": "t" }, body: JSON.stringify({ feed: "auction-house-a", useModel: false }) })).json()) as any;
    assert.equal(heal.status, "ready");
  } finally {
    s.close();
  }
});

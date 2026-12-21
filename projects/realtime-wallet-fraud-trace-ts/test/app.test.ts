import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

async function withServer(fn: (base: string) => Promise<void>) {
  const srv = createApp();
  await new Promise<void>((r) => srv.listen(0, r));
  try {
    await fn(`http://127.0.0.1:${(srv.address() as AddressInfo).port}`);
  } finally {
    srv.closeAllConnections();
    srv.close();
  }
}

const post = (base: string, path: string, body: unknown, s = "t1") =>
  fetch(`${base}${path}?session=${s}`, { method: "POST", body: JSON.stringify(body) }).then((r) => r.json() as Promise<any>);

test("health and the page answer", async () => {
  await withServer(async (base) => {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.match(await (await fetch(`${base}/`)).text(), /Real-time wallet ledger/);
  });
});

test("traffic, an attack, a trace and a tamper check work end to end", async () => {
  await withServer(async (base) => {
    const t = await post(base, "/api/traffic", { events: 500 });
    assert.ok(t.events >= 500 && t.perSecond > 0);
    const r = await post(base, "/api/scenario", { name: "cashout-wash" });
    assert.equal(r.alerts.length, 1);
    const player = r.alerts[0].player;
    const tr = await (await fetch(`${base}/api/trace?player=${player}&session=t1`)).json() as any;
    assert.equal(tr.alerts.length, 1);
    assert.equal(tr.chain.ok, true);
    const tp = await post(base, "/api/tamper", { seq: 0 });
    assert.equal(tp.verify.ok, false);
    assert.equal(tp.verify.brokenAt, 0);
  });
});

test("sessions are isolated and bad input is refused", async () => {
  await withServer(async (base) => {
    await post(base, "/api/traffic", { events: 50 }, "a");
    const b = await (await fetch(`${base}/api/state?session=b`)).json() as any;
    assert.equal(b.entries, 0);
    const bad = await fetch(`${base}/api/scenario?session=a`, { method: "POST", body: JSON.stringify({ name: "nope" }) });
    assert.equal(bad.status, 400);
    assert.equal((await fetch(`${base}/api/trace?player=ghost&session=a`)).status, 404);
  });
});

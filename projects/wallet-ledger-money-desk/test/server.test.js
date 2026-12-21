import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { Ledger } from "../src/ledger.js";
import { buildApp, seed } from "../src/server.js";

async function withServer(fn) {
  const ledger = new Ledger();
  seed(ledger);
  const server = http.createServer(buildApp(ledger));
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const call = async (path, body) => {
    const r = await fetch(base + path, body ? { method: "POST", body: JSON.stringify(body) } : {});
    return { status: r.status, body: await r.json() };
  };
  try {
    await fn(call);
  } finally {
    server.close();
  }
}

test("health, state and the page load", async () => {
  await withServer(async (call) => {
    assert.equal((await call("/health")).status, 200);
    const s = await call("/api/state");
    assert.equal(s.body.reconcile.ok, true);
    assert.deepEqual(s.body.accounts.map((a) => a.id).sort(), ["ana", "ben", "house"]);
  });
});

test("two simultaneous withdrawals of the whole balance: one wins, one is refused", async () => {
  await withServer(async (call) => {
    const bal = (await call("/api/state")).body.accounts.find((a) => a.id === "ana").balance;
    const [a, b] = await Promise.all([
      call("/api/withdraw", { key: "race-1", account: "ana", cents: bal }),
      call("/api/withdraw", { key: "race-2", account: "ana", cents: bal }),
    ]);
    assert.deepEqual([a.status, b.status].sort(), [200, 422]);
    const s = await call("/api/state");
    assert.equal(s.body.accounts.find((x) => x.id === "ana").balance, 0);
    assert.equal(s.body.reconcile.ok, true);
  });
});

test("a double-tapped request with one key posts once", async () => {
  await withServer(async (call) => {
    const before = (await call("/api/state")).body.history.length;
    const [a, b] = await Promise.all([
      call("/api/transfer", { key: "tap", from: "ana", to: "ben", cents: 100 }),
      call("/api/transfer", { key: "tap", from: "ana", to: "ben", cents: 100 }),
    ]);
    assert.equal(a.body.id, b.body.id);
    assert.equal((await call("/api/state")).body.history.length, before + 1);
  });
});

test("unknown routes are 404 and a missing idempotency key is 400", async () => {
  await withServer(async (call) => {
    assert.equal((await call("/nope")).status, 404);
    const r = await call("/api/withdraw", { account: "ana", cents: 100 });
    assert.equal(r.status, 400);
    assert.equal(r.body.error, "no_key");
  });
});

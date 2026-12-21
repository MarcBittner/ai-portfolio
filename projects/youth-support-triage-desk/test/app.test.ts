import test from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/server.ts";

async function withServer(fn: (base: string) => Promise<void>) {
  const s = createApp();
  await new Promise<void>((r) => s.listen(0, r));
  try {
    await fn(`http://127.0.0.1:${(s.address() as AddressInfo).port}`);
  } finally {
    s.close();
  }
}

const post = (base: string, body: unknown, session = "t") =>
  fetch(`${base}/api/messages`, { method: "POST", headers: { "x-session": session, "content-type": "application/json" }, body: JSON.stringify(body) });

test("same key twice creates one case and one page", async () => {
  await withServer(async (base) => {
    const msg = { key: "k1", age: 15, text: "I want to end it all tonight" };
    const a = await post(base, msg);
    assert.equal(a.status, 201);
    const b = await post(base, msg);
    assert.equal(b.status, 200);
    assert.equal(((await b.json()) as { duplicate: boolean }).duplicate, true);
    const m = (await (await fetch(`${base}/api/metrics`, { headers: { "x-session": "t" } })).json()) as { received: number; pages: number; duplicates: number };
    assert.deepEqual([m.received, m.pages, m.duplicates], [1, 1, 1]);
  });
});

test("audit log never contains message text", async () => {
  await withServer(async (base) => {
    await post(base, { key: "k2", age: 20, text: "secret-phrase about my exams" });
    const log = await (await fetch(`${base}/api/audit`, { headers: { "x-session": "t" } })).text();
    assert.ok(!log.includes("secret-phrase"));
  });
});

test("urgent cases sort first in the queue and can be acknowledged", async () => {
  await withServer(async (base) => {
    await post(base, { key: "a", age: 20, text: "just wanted to talk" });
    const u = (await (await post(base, { key: "b", age: 20, text: "I want to kill myself" })).json()) as { item: { id: string } };
    const q = (await (await fetch(`${base}/api/queue`, { headers: { "x-session": "t" } })).json()) as { items: { id: string }[] };
    assert.equal(q.items[0].id, u.item.id);
    const ack = await fetch(`${base}/api/queue/${u.item.id}/ack`, { method: "POST", headers: { "x-session": "t" } });
    assert.equal(((await ack.json()) as { item: { status: string } }).item.status, "acknowledged");
  });
});

test("rejects out-of-range age and empty text", async () => {
  await withServer(async (base) => {
    assert.equal((await post(base, { key: "x", age: 9, text: "hi" })).status, 400);
    assert.equal((await post(base, { key: "y", age: 15, text: "  " })).status, 400);
  });
});

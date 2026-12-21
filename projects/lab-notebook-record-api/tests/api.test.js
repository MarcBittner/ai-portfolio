import { test } from "node:test";
import assert from "node:assert/strict";
import { PROBES, runProbes } from "../src/review.js";
import { buildServer } from "../src/server.js";

test("every security probe passes against the real handler", async () => {
  const r = await runProbes();
  const failed = r.results.filter((x) => !x.pass).map((x) => x.name);
  assert.deepEqual(failed, []);
  assert.equal(r.total, PROBES.length + 1);
});

test("health and the front page are served", async () => {
  const server = buildServer();
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const page = await fetch(base + "/");
    assert.equal(page.status, 200);
    assert.match(await page.text(), /Notebook record API/);
    assert.equal((await fetch(`${base}/nope`)).status, 404);
  } finally {
    server.close();
  }
});

test("entry round trip sets an ETag and records history", async () => {
  const server = buildServer();
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const h = { "x-lab": "t-lab", "x-user": "alice", "content-type": "application/json" };
  try {
    const created = await fetch(`${base}/api/entries`, { method: "POST", headers: h, body: JSON.stringify({ title: "t", body: "a" }) });
    assert.equal(created.status, 201);
    assert.equal(created.headers.get("etag"), "1");
    const e = await created.json();
    const put = await fetch(`${base}/api/entries/${e.id}`, { method: "PUT", headers: { ...h, "if-match": "1" }, body: JSON.stringify({ body: "b" }) });
    assert.equal((await put.json()).revisions.length, 2);
    const audit = await (await fetch(`${base}/api/audit`, { headers: h })).json();
    assert.deepEqual(audit.events.map((x) => x.action), ["create", "revise"]);
  } finally {
    server.close();
  }
});

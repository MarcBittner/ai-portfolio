import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

const call = async (base: string, path: string, body?: unknown) => {
  const r = await fetch(base + path, { method: body ? "POST" : "GET", headers: { "x-session": "t" }, body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, json: (await r.json()) as any };
};

test("claim, review gate, idempotent post", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  try {
    assert.equal((await call(base, "/health")).json.ok, true);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    const st = (await call(base, "/api/state")).json;
    assert.equal(st.scenarios.length, 4);

    const claim = (await call(base, "/api/claim", { scenario: "messy-cat" })).json;
    assert.deepEqual(claim.review, [4, 5]);
    const codes = claim.lines.map((l: any) => l.code);
    assert.equal((await call(base, "/api/post", { scenario: "messy-cat", codes })).status, 400);
    const edited = [...codes.slice(0, 4), "NONE", "NONE"];
    assert.equal((await call(base, "/api/post", { scenario: "messy-cat", codes: edited })).status, 409);
    assert.equal((await call(base, "/api/post", { scenario: "messy-cat", codes: [...codes.slice(0, 4), "BOGUS", "NONE"], confirmed: [4, 5] })).status, 400);
    const ok = await call(base, "/api/post", { scenario: "messy-cat", codes: edited, confirmed: [4, 5] });
    assert.equal(ok.status, 200);
    assert.equal(ok.json.duplicate, false);
    const dup = await call(base, "/api/post", { scenario: "messy-cat", codes: edited, confirmed: [4, 5] });
    assert.equal(dup.json.duplicate, true);
    const miso = dup.json.members.find((m: any) => m.id === "m-miso");
    assert.equal(miso.benefits.find((b: any) => b.code === "EXAM").used, 1);

    const ev = (await call(base, "/api/eval")).json;
    assert.equal(ev.gates["v1-phrase-rules"].passed, true);
    assert.equal(ev.gates["v2-any-keyword"].passed, false);
  } finally {
    s.close();
  }
});

test("model proposals are labelled and validated", async () => {
  const gw = createServer((req, res) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ choices: [{ message: { content: "NONE" } }], x_tier: "fallback", x_label: "small CPU model" }));
  }).listen(0);
  await new Promise((r) => gw.once("listening", r));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gw.address() as { port: number }).port}`;
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  try {
    const claim = (await call(base, "/api/claim", { scenario: "messy-cat", useModel: true })).json;
    assert.equal(claim.lines[4].source, "model");
    assert.equal(claim.lines[4].code, "NONE");
    assert.equal(claim.lines[5].code, "NONE");
    assert.match(claim.note, /small CPU model/);
  } finally {
    delete process.env.LLM_GATEWAY_URL;
    s.close();
    gw.close();
  }
});

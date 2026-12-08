import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

const call = async (base: string, path: string, body?: unknown) => {
  const r = await fetch(base + path, { method: body ? "POST" : "GET", headers: { "x-session": "t" }, body: body ? JSON.stringify(body) : undefined });
  return { status: r.status, json: (await r.json()) as any };
};

test("claim, confirmation gate, idempotent submit, overlap refusal", async () => {
  const s = createServer(handle).listen(0);
  await new Promise((r) => s.once("listening", r));
  const base = `http://127.0.0.1:${(s.address() as { port: number }).port}`;
  try {
    assert.equal((await call(base, "/health")).json.ok, true);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    assert.equal((await call(base, "/api/state")).json.scenarios.length, 4);

    const claim = (await call(base, "/api/claim", { scenario: "messy-day" })).json;
    assert.deepEqual(claim.review, [1, 3]);
    const codes = claim.segments.map((l: any) => l.code);
    assert.equal((await call(base, "/api/post", { scenario: "messy-day", codes })).status, 400);
    const edited = [...codes]; edited[1] = "97153"; edited[3] = "97156";
    assert.equal((await call(base, "/api/post", { scenario: "messy-day", codes: edited })).status, 409);
    assert.equal((await call(base, "/api/post", { scenario: "messy-day", codes: edited.map((c: string, i: number) => (i === 1 ? "BOGUS" : c)), confirmed: [1, 3] })).status, 400);
    const ok = await call(base, "/api/post", { scenario: "messy-day", codes: edited, confirmed: [1, 3] });
    assert.equal(ok.status, 200);
    assert.equal(ok.json.duplicate, false);
    assert.equal(ok.json.adjudication.deniedUnits, 5 + 2);
    const dup = await call(base, "/api/post", { scenario: "messy-day", codes: edited, confirmed: [1, 3] });
    assert.equal(dup.json.duplicate, true);
    const juniper = dup.json.clients.find((c: any) => c.id === "c-juniper");
    assert.equal(juniper.codes.find((c: any) => c.code === "97153").used, 240);

    const ov = (await call(base, "/api/claim", { scenario: "overlap" })).json;
    assert.deepEqual(ov.adjudication.overlaps, [[0, 1]]);
    const ovPost = await call(base, "/api/post", { scenario: "overlap", codes: ov.segments.map((l: any) => l.code ?? "97153"), confirmed: [] });
    assert.equal(ovPost.status, 409);
    assert.equal((await call(base, "/api/claim", { scenario: "overlap", note: "garbage" })).status, 400);

    const ev = (await call(base, "/api/eval")).json;
    assert.equal(ev.gates["v1-phrase-rules"].passed, true);
    assert.equal(ev.gates["v2-any-keyword"].passed, false);
  } finally {
    s.close();
  }
});

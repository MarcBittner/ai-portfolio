import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createApp } from "../src/app.ts";
import { seedCases } from "../src/data.ts";
import { checkDraft, draftLetter, offlineDraft } from "../src/letter.ts";
import { SimAws } from "../src/pipeline.ts";
import { Collection, matches } from "../src/store.ts";
import { screenCase } from "../src/subro.ts";

const byId = (id: string) => seedCases().find((c) => c.id === id)!;

test("filter documents follow MongoDB operator semantics", () => {
  const d = { a: 5, s: "x", n: { k: 1 } };
  assert.ok(matches(d, { a: { $gte: 5, $lt: 6 } }));
  assert.ok(!matches(d, { a: { $in: [1, 2] } }));
  assert.ok(matches(d, { $or: [{ s: "y" }, { "n.k": 1 }] }));
  assert.throws(() => matches(d, { a: { $regex: "x" } }), /unsupported operator/);
});

test("pro-rata recovery, deductible included, capped at the other policy limit", () => {
  const s = screenCase(byId("C-1002"));
  assert.equal(s.expected, Math.round((9240 + 1000) * 0.5));
  const big = screenCase({ ...byId("C-1007"), tortPolicyLimit: 50000 });
  assert.equal(big.expected, 50000);
  assert.ok(big.cappedByLimit);
});

test("not recoverable: no third party, mostly at fault, limitation passed", () => {
  assert.equal(screenCase(byId("C-1006")).recoverable, false);
  assert.equal(screenCase(byId("C-1005")).recoverable, false);
  assert.equal(screenCase(byId("C-1002"), "2027-01-02").recoverable, false);
});

test("a limitation date inside 90 days is flagged and raises priority", () => {
  const near = screenCase(byId("C-1001"));
  const far = screenCase(byId("C-1001"), "2025-02-01");
  assert.ok(near.reasons.some((r) => r.includes("days away")));
  assert.ok(near.priority > far.priority);
});

test("a draft with an invented amount fails the figure check", () => {
  const c = byId("C-1001");
  const s = screenCase(c);
  assert.deepEqual(checkDraft(offlineDraft(c, s), c, s), []);
  const bad = checkDraft("Pay $99,000 within 30 days. We will sue.", c, s);
  assert.equal(bad.length, 3);
});

test("a model draft that fails the check is replaced by the template", async () => {
  const c = byId("C-1001");
  const s = screenCase(c);
  const fake = (async () => new Response(JSON.stringify({ choices: [{ message: { content: "Pay $1,000,000 now." } }], x_tier: "fallback" }))) as typeof fetch;
  const d = await draftLetter(c, s, "v", "http://gw", fake);
  assert.equal(d.tier, "template");
  assert.match(d.label, /failed the figure check/);
  assert.deepEqual(d.problems, []);
  assert.ok(d.rejected!.length > 0);
  const good = (async () =>
    new Response(JSON.stringify({ choices: [{ message: { content: `Please pay $${s.expected.toLocaleString("en-US")} within 30 days.` } }], x_tier: "fallback", x_label: "small model" }))) as typeof fetch;
  assert.equal((await draftLetter(c, s, "v", "http://gw", good)).tier, "fallback");
});

test("a valid event reaches S3; a malformed one lands in the dead-letter queue after 3 receives", async () => {
  const aws = new SimAws();
  aws.enqueue("screen", JSON.stringify({ ...byId("C-1001"), id: "C-9" }));
  aws.enqueue("screen", JSON.stringify({ id: "C-bad", lossDate: "2026-01-01" }));
  await aws.drain();
  assert.deepEqual([...aws.s3.keys()], ["demands/C-9.txt"]);
  assert.equal(aws.dlq.length, 1);
  assert.equal(aws.dlq[0]!.receives, 3);
  assert.match(aws.dlq[0]!.error, /missing "state"/);
});

test("HTTP: query, send, and refuse a non-recoverable case", async () => {
  const app = createApp("/nonexistent", new Collection(seedCases()), new SimAws());
  const srv = app.listen(0);
  const base = `http://127.0.0.1:${(srv.address() as { port: number }).port}`;
  const post = (p: string, b: unknown = {}) => fetch(base + p, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(b) });
  try {
    const rows = (await (await post("/api/cases/query", { filter: { state: "CA" } })).json()) as { id: string }[];
    assert.deepEqual(rows.map((r) => r.id).sort(), ["C-1001", "C-1007"]);
    assert.equal((await post("/api/cases/query", { filter: { a: { $bad: 1 } } })).status, 400);
    assert.equal((await post("/api/cases/C-1006/send")).status, 409);
    assert.equal((await post("/api/cases/C-1001/send")).status, 200);
    assert.equal((await fetch(base + "/health")).status, 200);
  } finally {
    srv.close();
  }
});

test("every Lambda in the template has a scoped policy and no wildcard action", () => {
  const t = readFileSync(new URL("../serverless/template.yaml", import.meta.url), "utf8");
  assert.ok(!/Action:\s*["']?\*|s3:\*|sqs:\*/.test(t));
  assert.equal((t.match(/Type: AWS::Serverless::Function/g) ?? []).length, 3);
  assert.equal((t.match(/maxReceiveCount/g) ?? []).length, 2);
});

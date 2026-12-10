import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { ALL_OFF, ALL_ON, Chat } from "../src/chat.ts";
import { openDb } from "../src/db.ts";
import { evaluate } from "../src/evaluate.ts";
import { comparePlans } from "../src/queryplan.ts";
import { createApp } from "../src/server.ts";
import { NO_FAULTS, SCENARIOS, simulate } from "../src/sim.ts";
import { parseCause, REPORTS, rules, verdict } from "../src/triage.ts";

const msg = (id: string) => ({ conversation: "c", sender: "a", clientMsgId: id, body: id, clientSentAt: 0 });

test("a retried send returns the first message and burns no sequence number", async () => {
  const chat = new Chat(await openDb(), ALL_ON);
  const first = await chat.send(msg("x"));
  const retry = await chat.send(msg("x"));
  assert.equal(retry.deduped, true);
  assert.equal(retry.message.id, first.message.id);
  assert.equal((await chat.send(msg("y"))).message.seq, 2);
});

test("concurrent sends get a gapless sequence", async () => {
  const chat = new Chat(await openDb(), ALL_ON);
  const ids = Array.from({ length: 25 }, (_, i) => `m${i}`);
  await Promise.all([...ids, ...ids].map((id) => chat.send(msg(id))));
  assert.deepEqual((await chat.after("c", 0)).map((m) => m.seq), ids.map((_, i) => i + 1));
});

test("read position never moves backwards", async () => {
  const chat = new Chat(await openDb(), ALL_ON);
  for (const id of ["a", "b", "c"]) await chat.send(msg(id));
  await chat.markRead("c", "b", 3);
  assert.equal(await chat.markRead("c", "b", 1), 3);
  assert.equal(await chat.unread("c", "b"), 0);
});

test("the bad night breaks every promise without guards and none with them", async () => {
  const db = await openDb();
  const faults = SCENARIOS[0].faults;
  assert.deepEqual((await simulate(db, ALL_OFF, faults)).checks.filter((c) => c.ok), []);
  assert.deepEqual((await simulate(db, ALL_ON, faults)).checks.filter((c) => !c.ok), []);
});

test("with no faults the order and storage promises hold either way", async () => {
  const db = await openDb();
  for (const guards of [ALL_ON, ALL_OFF]) {
    const failed = (await simulate(db, guards, NO_FAULTS)).checks.filter((c) => !c.ok).map((c) => c.id);
    assert.deepEqual(failed, guards === ALL_ON ? [] : ["push"]);
  }
});

test("random fault mixes: guarded never fails, every check can fail", async () => {
  const report = await evaluate(await openDb(), 40);
  assert.equal(report.passed, true, JSON.stringify(report.rows));
});

test("the composite index replaces a full scan", async () => {
  const plans = await comparePlans();
  assert.match(plans.without.node, /Seq Scan/);
  assert.match(plans.with.node, /Index/);
});

test("triage rules and the evidence check", async () => {
  for (const r of REPORTS) assert.equal(rules(r.text), r.cause, r.text);
  assert.equal(parseCause("Unread."), "unread");
  assert.equal(parseCause("no idea"), null);
  const run = await simulate(await openDb(), ALL_OFF, SCENARIOS.find((s) => s.id === "lost-ack")!.faults);
  assert.equal(verdict("once", run.checks).supported, true);
  assert.equal(verdict("order", run.checks).supported, false);
});

test("http: health, run, triage, limits", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const server = await createApp();
  await new Promise<void>((done) => server.listen(0, done));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) });
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const run: any = await (await post("/api/run", { scenario: "bad-night" })).json();
    assert.equal(run.guarded.stored, run.guarded.sent);
    assert.ok(run.unguarded.stored > run.unguarded.sent);
    const triage: any = await (await post("/api/triage", { scenario: "bad-night", report: REPORTS[0].text })).json();
    assert.equal(triage.cause, "once");
    assert.match(triage.source, /keyword rules/);
    assert.equal((await post("/api/run", { scenario: "nope" })).status, 404);
    assert.equal((await post("/api/triage", { report: "x".repeat(5000) })).status, 413);
  } finally {
    server.close();
  }
});

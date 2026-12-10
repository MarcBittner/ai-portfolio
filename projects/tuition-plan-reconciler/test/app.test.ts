import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import type { AddressInfo } from "node:net";
import { openDb } from "../src/db.ts";
import { parseEvent, sign } from "../src/engine.ts";
import { evaluate, randomRun } from "../src/evaluate.ts";
import { noteOk, parseReply, rules } from "../src/explain.ts";
import { apply, gate, reconcile, seedDay } from "../src/reconcile.ts";
import { SAMPLE } from "../src/scenarios.ts";
import { createApp } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
  fetch(base + path, { method: "POST", headers, body: typeof body === "string" ? body : JSON.stringify(body) });

test("every failure is handled with protections on and shows with them off", async () => {
  const report = await evaluate(await openDb(), 100);
  assert.equal(report.passed, report.total, JSON.stringify(report.rows));
  assert.deepEqual(report.rows.filter((r) => r.unprotected), []);
  assert.deepEqual(report.random, { runs: 100, balanced: 100 });
});

test("the random runs can fail: without protections most of them do", async () => {
  const db = await openDb();
  let wrong = 0;
  for (let seed = 1; seed <= 20; seed++) if (!(await randomRun(db, seed, false))) wrong++;
  assert.ok(wrong > 5, `only ${wrong} failed`);
});

test("an event whose amount sign does not match its type is refused", () => {
  const e = { id: "e", ref: "r", installment: "i" };
  assert.equal(parseEvent(JSON.stringify({ ...e, type: "payment.succeeded", amount_cents: -5 })), null);
  assert.equal(parseEvent(JSON.stringify({ ...e, type: "payment.refunded", amount_cents: 5 })), null);
  assert.equal(parseEvent("null"), null);
});

test("the day reconciles to the cent, with each planted problem named", async () => {
  const db = await openDb();
  await seedDay(db);
  const r = await reconcile(db);
  assert.equal(r.unexplained_cents, 0);
  assert.deepEqual(
    r.differences.map((d) => d.cause).sort(),
    ["missed_payment", "missed_refund", "no_payment_behind_it", "processor_fees", "school_post_failed", "settles_tomorrow"],
  );
});

test("approved fixes close their differences once, and wrong actions are blocked", async () => {
  const db = await openDb();
  const engine = await seedDay(db);
  const escalated = new Set<string>();
  const before = await reconcile(db);
  const manual = before.differences.find((d) => d.cause === "no_payment_behind_it")!;
  assert.equal(gate(manual, "post_to_school").allowed, false);
  assert.equal((await apply(engine, manual, "replay_event", escalated)).applied, false);
  for (const d of before.differences.filter((d) => d.fix === "replay_event" || d.fix === "post_to_school")) {
    assert.equal((await apply(engine, d, d.fix, escalated)).applied, true);
    await apply(engine, d, d.fix, escalated);
  }
  const after = await reconcile(db, escalated);
  assert.deepEqual(after.differences.map((d) => d.cause).sort(), ["no_payment_behind_it", "processor_fees", "settles_tomorrow"]);
  assert.equal(after.unexplained_cents, 0);
});

test("a model note with an invented figure is thrown away", async () => {
  const db = await openDb();
  await seedDay(db);
  const d = (await reconcile(db)).differences.find((x) => x.cause === "missed_payment")!;
  assert.equal(noteOk("Luis paid $960.00.", d), true);
  assert.equal(noteOk("Luis owes $1,200.", d), false);
  const bad = parseReply('{"action":"replay_event","note":"Refund him $5,000 now"}', d, "m")!;
  assert.equal(bad.note_replaced, true);
  assert.doesNotMatch(bad.note, /5,000/);
  assert.equal(parseReply('{"action":"delete_ledger","note":"x"}', d, "m"), null);
  assert.equal(parseReply('{"action":"replay_event","note":"Please look at this."}', d, "m")!.note_replaced, true);
  assert.equal(parseReply('{"action":"no_action","note":"Luis is fine."}', d, "m")!.note_replaced, true);
  assert.equal(parseReply('{"action":"replay_event","note":"Luis paid $960.00."}', d, "m")!.note_replaced, false);
  assert.equal(rules(d).action, "replay_event");
});

test("webhook endpoint checks the signature and ignores a retry", async () => {
  await post("/api/run", { scenario: "forged" });
  const body = JSON.stringify({ id: "evt_1", type: "payment.succeeded", ref: "ch_1", installment: SAMPLE.id, amount_cents: SAMPLE.amount_cents });
  assert.equal((await post("/webhooks/payments", body, { "x-signature": "nope" })).status, 401);
  const send = async () => (await (await post("/webhooks/payments", body, { "x-signature": sign(body) })).json()).result;
  assert.equal(await send(), "posted to ledger and school account");
  assert.equal(await send(), "duplicate delivery, ignored");
});

test("explain and approve over HTTP without a model", async () => {
  const day = await (await post("/api/reset-day", {})).json();
  const d = day.differences.find((x: any) => x.cause === "school_post_failed");
  const answer = await (await post("/api/explain", { key: d.key })).json();
  assert.equal(answer.action, "post_to_school");
  assert.match(answer.source, /rules/);
  const done = await (await post("/api/approve", { key: d.key, action: answer.action })).json();
  assert.equal(done.applied, true);
  assert.equal(done.reconciliation.differences.length, day.differences.length - 1);
});

test("large, unknown and bad requests are refused", async () => {
  assert.equal((await post("/webhooks/payments", "x".repeat(20_000))).status, 413);
  assert.equal((await post("/api/run", { scenario: "nope" })).status, 404);
  assert.equal((await post("/api/approve", { key: "x", action: "drop" })).status, 400);
  assert.equal((await post("/api/explain", { key: "nope" })).status, 404);
});

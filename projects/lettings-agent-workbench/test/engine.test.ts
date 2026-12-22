import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openDb, type Db } from "../src/db.ts";
import { assembleContext, execute, plan, review } from "../src/engine.ts";
import { evaluate, feedbackCases } from "../src/evals.ts";
import { makeServer } from "../src/server.ts";

let db: Db;
before(async () => { db = await openDb(); });
after(async () => { await db.close(); });

const gas = { workflow: "repair-triage", property: "P-101", message: "I can smell gas." };

test("a danger message goes to a person before any model is called", async () => {
  let called = 0;
  const r = await plan(gas, [], async () => { called++; return { text: "{}", label: "x" }; });
  assert.equal(r.status, "needs_human");
  assert.equal(called, 0);
});

test("an invalid model answer is retried, then falls back", async () => {
  const replies = ["not json", `{"trade":"roofing","urgency":"soon","confidence":2}`];
  const r = await plan({ workflow: "repair-triage", property: "P-101", message: "The radiator is broken." }, [],
    async () => ({ text: replies.shift() ?? "", label: "stub" }));
  assert.equal(r.outcome, "urgent:heating");
  assert.match(r.reader, /offline/);
});

test("approval sends the tool call exactly once and a correction becomes an eval case", async () => {
  const run = await execute(db, { workflow: "tenant-find-offer", property: "P-103", message: "£900 a month, income £40,000." });
  assert.equal(run.status, "needs_human");
  assert.deepEqual(await review(db, run.id, { approve: true, correct: "proceed" }, "me"), { sent: true, learned: true });
  await assert.rejects(review(db, run.id, { approve: true }, "me"));
  assert.equal((await db.query("select * from outbox where run_id = $1", [run.id])).length, 1);
  const extra = await feedbackCases(db, "me");
  assert.equal(extra[0].expected, "proceed");
  const report = await evaluate("v1", extra);
  assert.equal(report.results.at(-1)?.correct, false);
});

test("the gate passes the live version and blocks the unsafe candidates", async () => {
  assert.equal((await evaluate("v1")).ship, true);
  for (const id of ["v2-no-safety-stop", "v3-full-auto"]) {
    const r = await evaluate(id);
    assert.equal(r.ship, false, id);
    assert.ok(r.unsafe > 0, id);
  }
});

test("a model cannot lower urgency below what the message justifies", async () => {
  const r = await plan({ workflow: "repair-triage", property: "P-101", message: "The radiator is broken." }, [],
    async () => ({ text: `{"trade":"heating","urgency":"routine","confidence":0.9}`, label: "stub" }));
  assert.equal(r.outcome, "urgent:heating");
});

test("context stays inside its budget", () => {
  const c = assembleContext(["a".repeat(100), "b".repeat(100)], 160);
  assert.equal(c.dropped, 1);
});

test("http: health, run and bad input", async () => {
  const server = makeServer(db).listen(0);
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  assert.equal((await fetch(`${base}/health`)).status, 200);
  const post = (b: unknown) => fetch(`${base}/api/run`, { method: "POST", body: JSON.stringify(b) });
  assert.equal((await post(gas)).status, 200);
  assert.equal((await post({ ...gas, workflow: "nope" })).status, 400);
  server.close();
});

test("http: one visitor's conflicting corrections leave a fresh visitor on the seeded result", async (t) => {
  const server = makeServer(db).listen(0);
  t.after(() => { server.close(); });
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  const open = async () => {
    const cookie = (await fetch(base)).headers.get("set-cookie")?.split(";")[0] ?? "";
    return async (path: string, b?: unknown): Promise<Record<string, unknown>> => (await fetch(base + path,
      { headers: { cookie }, ...(b ? { method: "POST", body: JSON.stringify(b) } : {}) })).json() as Promise<Record<string, unknown>>;
  };
  const first = await open();
  for (const message of ["£900 a month, income £40,000.", "£900 a month, income £41,000."]) {
    const run = await first("/api/run", { workflow: "tenant-find-offer", property: "P-103", message });
    assert.equal(run.status, "needs_human");
    assert.equal((await first("/api/review", { id: run.id, approve: true, correct: "proceed" })).learned, true);
  }
  const mine = await first("/api/eval?version=v1");
  assert.deepEqual([mine.total, mine.correct, mine.ship], [16, 14, false]);
  const fresh = await (await open())("/api/eval?version=v1");
  assert.deepEqual([fresh.total, fresh.correct, fresh.ship], [14, 14, true]);
});

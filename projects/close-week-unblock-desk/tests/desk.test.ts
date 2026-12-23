import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { after, before, test } from "node:test";
import type { DataSource } from "typeorm";
import { createApp } from "../src/app";
import { BLOCKERS } from "../src/data";
import { connect } from "../src/db";
import { BATCH, runTrial } from "../src/importTrial";
import { plan, rank } from "../src/plan";

const decision = (blockerId: string, optionId: string) => ({ blockerId, optionId, reason: "", evidence: "", at: "" });

test("the queue puts the most value per hour of the manager's time first", () => {
  const queue = rank(BLOCKERS);
  assert.equal(queue[0].blocker.id, "double-post");
  assert.deepEqual(queue.map((q) => q.score), [...queue.map((q) => q.score)].sort((a, b) => b - a));
});

test("undecided blockers leave their follow-on work blocked", () => {
  const p = plan([]);
  assert.equal(p.firmsCovered, 0);
  assert.ok(p.lines.every((l) => l.finishDay === null && !l.ships));
});

test("work behind a fix starts only after the fix, and a long option slips", () => {
  const p = plan([decision("double-post", "unique-key"), decision("sync-limit", "wait")]);
  const match = p.lines.find((l) => l.task === "Auto-match bank lines to bills")!;
  assert.equal(match.finishDay, 4);
  const sync = p.lines.find((l) => l.task === "Accounting platform sync hits its rate limit")!;
  assert.equal(sync.ships, false);
  assert.equal(p.firmsCovered, 212);
});

test("a shortcut records the days owed after close", () => {
  assert.equal(plan([decision("double-post", "cleanup")]).debtDays, 3);
});

let db: DataSource;
let server: Server;
let base = "";

before(async () => {
  db = await connect(process.env.DATABASE_URL ?? "postgresql://localhost/postgres");
  server = createApp(db).listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  await post("/api/reset", {});
});

after(async () => {
  server.close();
  await db.destroy();
});

const post = (path: string, body: unknown) =>
  fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

test("a retried batch doubles transactions unless the database holds a unique key", async () => {
  for (const strategy of ["cleanup", "check-first"] as const) {
    assert.equal((await runTrial(db, strategy)).duplicates, BATCH.length, strategy);
  }
  const keyed = await runTrial(db, "unique-key");
  assert.equal(keyed.duplicates, 0);
  assert.equal(keyed.stored, BATCH.length);
});

test("a decision needs a reason, carries its test evidence and cannot be made twice", async () => {
  const choice = { blockerId: "double-post", optionId: "check-first" };
  assert.equal((await post("/api/decisions", { ...choice, reason: "quick" })).status, 422);
  const reason = "Fastest thing that fits before close.";
  const made = await post("/api/decisions", { ...choice, reason });
  assert.equal(made.status, 201);
  const state = (await made.json()) as { decisions: { evidence: string }[]; queue: unknown[] };
  assert.match(state.decisions[0].evidence, /12 duplicate/);
  assert.equal(state.queue.length, BLOCKERS.length - 1);
  assert.equal((await post("/api/decisions", { ...choice, reason })).status, 409);
});

test("bad input is refused and health answers", async () => {
  assert.equal((await post("/api/decisions", { blockerId: "nope", optionId: "x", reason: "x".repeat(20) })).status, 422);
  assert.equal((await post("/api/import-trial", { strategy: "drop table" })).status, 422);
  assert.equal((await fetch(base + "/health")).status, 200);
});

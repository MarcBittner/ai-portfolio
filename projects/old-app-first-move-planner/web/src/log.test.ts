import { expect, test } from "vitest";
import { readLog } from "./log";

const REQUEST = `[a1] Started POST "/visits" for 10.0.0.4 at 2026-11-02 09:14:03 +0000
[a1] Processing by VisitsController#create as JSON
[b2] Started GET "/articles/77?page=2" for 10.0.0.9 at 2026-11-02 09:14:03 +0000
[a1]   Patient Load (0.4ms)  SELECT "patients".* FROM "patients" WHERE "patients"."id" = $1 LIMIT $2  [["id", 5], ["LIMIT", 1]]
[a1]   TRANSACTION (0.1ms)  BEGIN
[a1]   Slot Load (0.4ms)  SELECT "slots".* FROM "slots" WHERE "slots"."id" = $1 FOR UPDATE
[b2]   Article Load (0.3ms)  SELECT "articles".* FROM "articles" INNER JOIN "topics" ON "topics"."id" = "articles"."topic_id"
[a1]   Slot Update (0.4ms)  UPDATE "slots" SET "taken" = $1, "updated_at" = $2 WHERE "slots"."id" = $3
[a1]   Visit Create (0.6ms)  INSERT INTO "visits" ("patient_id", "slot_id") VALUES ($1, $2) RETURNING "id"
[a1]   TRANSACTION (1.1ms)  COMMIT
[a1] Completed 201 Created in 43ms (ActiveRecord: 3.0ms)
[b2] Completed 200 OK in 9ms
`;

test("two requests that overlap are kept apart by their tag", () => {
  const r = readLog(REQUEST);
  expect(r.endpoints.map((e) => [e.id, e.calls])).toEqual([["GET /articles/:id", 1], ["POST /visits", 1]]);
  const visits = r.endpoints[1];
  expect(visits.txs).toEqual([{ count: 1, writes: [{ table: "slots", ops: ["update"], cols: ["taken"], locked: true }, { table: "visits", ops: ["insert"], cols: [], locked: false }] }]);
  expect(visits.reads).toEqual([{ table: "patients", count: 1, fresh: false }, { table: "slots", count: 1, fresh: true }]);
  expect(r.endpoints[0].reads.map((x) => x.table)).toEqual(["articles", "topics"]);
});

test("a transaction that was rolled back wrote nothing, and the request failed", () => {
  const r = readLog(REQUEST.replace("COMMIT", "ROLLBACK").replace("Completed 201 Created", "Completed 500 Internal Server Error"));
  expect(r.endpoints[1]).toMatchObject({ failed: 1, txs: [] });
});

test("a write outside a transaction stands alone", () => {
  const r = readLog(`Started PATCH "/a/1"\n  A Update (0.1ms)  UPDATE \`a\` SET \`x\` = 1 WHERE id = 1\n  B Update (0.1ms)  UPDATE \`b\` SET \`x\` = 1\nCompleted 200 OK in 1ms\n`);
  expect(r.endpoints[0].txs.map((t) => t.writes.map((w) => w.table))).toEqual([["a"], ["b"]]);
});

test("jobs count as well, and long ids become :id", () => {
  const r = readLog(`[ActiveJob] [ReminderJob] [77] Performing ReminderJob (Job ID: 77) from Async(default)
[ActiveJob] [ReminderJob] [77]   Message Create (0.1ms)  INSERT INTO "messages" ("a") VALUES (1)
[ActiveJob] [ReminderJob] [77] Performed ReminderJob (Job ID: 77) from Async(default) in 4ms
Started GET "/files/0b5d2f4e-1111-4222-8333-444455556666/show"
Completed 200 OK in 1ms`);
  expect(r.endpoints.map((e) => e.id)).toEqual(["GET /files/:id/show", "ReminderJob"]);
});

test("logger prefixes, colours, cached reads and schema reads are skipped", () => {
  const r = readLog(`I, [2026-11-02T09:14:03.120 #31]  INFO -- : [x] Started GET "/a" for ::1
D, [2026-11-02T09:14:03.121 #31] DEBUG -- : [x]   \u001b[1m\u001b[36mA Load (0.1ms)\u001b[0m  \u001b[1m\u001b[34mSELECT "a".* FROM "a"\u001b[0m
D, [2026-11-02T09:14:03.122 #31] DEBUG -- : [x]   CACHE B Load (0.0ms)  SELECT "b".* FROM "b"
D, [2026-11-02T09:14:03.123 #31] DEBUG -- : [x]   SCHEMA (0.1ms)  SELECT c FROM "c"
I, [2026-11-02T09:14:03.124 #31]  INFO -- : [x] Completed 200 OK in 1ms`);
  expect(r.endpoints[0].reads.map((x) => x.table)).toEqual(["a"]);
});

test("text that is no log gives nothing and says how much it could not place", () => {
  const r = readLog("hello\n  X Create (0.1ms)  INSERT INTO \"x\" (a) VALUES (1)\n");
  expect(r.endpoints).toEqual([]);
  expect(r.unplaced).toBe(1);
});

test("a request that never completes keeps only what it committed", () => {
  const r = readLog(REQUEST.split("[a1]   TRANSACTION (1.1ms)")[0]);
  expect(r.endpoints.find((e) => e.id === "POST /visits")!.txs).toEqual([]);
});

test("a row that is only locked belongs to the transaction too", () => {
  const r = readLog(REQUEST.split("\n").filter((l) => !l.includes("UPDATE \"slots\"")).join("\n"));
  expect(r.endpoints[1].txs[0].writes[0]).toEqual({ table: "slots", ops: ["lock"], cols: [], locked: true });
});

test("an insert that changes the row if it is there already counts as a change", () => {
  const ops = (tail: string) => readLog(`Started POST "/a"\n  A Upsert (0.1ms)  INSERT INTO "a" ("k") VALUES (1) ${tail}\nCompleted 200 OK\n`).endpoints[0].txs[0].writes[0].ops;
  expect(ops(`ON CONFLICT ("k") DO UPDATE SET "n" = 2`)).toEqual(["insert", "update"]);
  expect(ops("ON DUPLICATE KEY UPDATE `n` = 2")).toEqual(["insert", "update"]);
  expect(ops("ON CONFLICT DO NOTHING")).toEqual(["insert"]);
});

test("a line break character inside a value does not stop the reading", () => {
  const r = readLog(`Started POST "/a"\n  A Create (0.1ms)  INSERT INTO "a" ("k") VALUES ('one\u2028two\rthree')\nCompleted 200 OK\n`);
  expect(r.endpoints[0].txs[0].writes[0].table).toBe("a");
});

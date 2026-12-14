import assert from "node:assert/strict";
import { test } from "node:test";
import { classify } from "../src/classify";
import { openDb } from "../src/db";
import { Desk, Refused } from "../src/store";
import { buildApp } from "../src/app";

const fresh = async () => {
  const db = await openDb();
  return { db, desk: new Desk(db) };
};

const refusal = async (p: Promise<unknown>) => {
  try {
    await p;
  } catch (e) {
    assert.ok(e instanceof Refused, `expected Refused, got ${e}`);
    return e;
  }
  assert.fail("expected a refusal");
};

test("spelling is a typo; a time, a negation or a rewrite is substantive", () => {
  assert.equal(classify("And you recieved the bill?", "And you received the bill?").kind, "typo");
  assert.equal(classify("About 4:30 in the afternoon.", "About 2:30 in the afternoon.").kind, "substantive");
  assert.equal(classify("No, I did not inspect it.", "Yes, I did inspect it.").kind, "substantive");
  assert.equal(classify("There were 14 pallets.", "There were 14 pallets!").kind, "typo");
  assert.equal(classify("I was at the loading desk.", "The driver was waiting outside the gate entirely.").kind, "substantive");
});

test("the original line is stored by the server and survives acceptance", async () => {
  const { db, desk } = await fresh();
  const r = await desk.submit("okafor", 15, 1, "And you received the bill of lading at that time?", null);
  assert.equal(r.kind, "typo");
  await desk.decide(r.id, "accept");
  const v = await desk.view("okafor");
  assert.equal(v.lines.find((l) => l.page === 15 && l.line === 1)!.body, "And you recieved the bill of lading at that time?");
  assert.equal(v.errata[0].status, "accepted");
  await db.close();
});

test("a substantive change without a reason is refused by the database check", async () => {
  const { db, desk } = await fresh();
  const e = await refusal(desk.submit("okafor", 14, 4, "About 2:30 in the afternoon, I think.", null));
  assert.equal(e instanceof Refused && e.code, "reason_required");
  const n = await db.query<{ n: number }>("select count(*)::int as n from errata");
  assert.equal(n.rows[0].n, 0);
  await desk.submit("okafor", 14, 4, "About 2:30 in the afternoon, I think.", "I checked the gate log afterwards.");
  await db.close();
});

test("a second change on a line with one pending is refused until it is decided", async () => {
  const { db, desk } = await fresh();
  const a = await desk.submit("okafor", 15, 1, "And you received the bill of lading at that time?", null);
  const e = await refusal(desk.submit("okafor", 15, 1, "And you received the bills of lading at that time?", null));
  assert.equal(e instanceof Refused && e.code, "already_pending");
  await desk.decide(a.id, "reject");
  await desk.submit("okafor", 15, 1, "And you received the bills of lading at that time?", null);
  await db.close();
});

test("a closed review window refuses new changes", async () => {
  const { db, desk } = await fresh();
  const e = await refusal(desk.submit("lindqvist", 31, 4, "It was recorded on March 5th.", "I misread the log."));
  assert.equal(e instanceof Refused && e.code, "window_closed");
  await db.close();
});

test("a line that does not exist is refused", async () => {
  const { db, desk } = await fresh();
  const e = await refusal(desk.submit("okafor", 99, 1, "anything at all", null));
  assert.equal(e instanceof Refused && e.code, "no_such_line");
  await db.close();
});

test("certify needs every change decided, then locks the record, trigger included", async () => {
  const { db, desk } = await fresh();
  const a = await desk.submit("okafor", 15, 1, "And you received the bill of lading at that time?", null);
  const open = await refusal(desk.certify("okafor"));
  assert.equal(open instanceof Refused && open.code, "pending_errata");
  await desk.decide(a.id, "accept");
  await desk.certify("okafor");
  const e = await refusal(desk.submit("okafor", 14, 2, "I was at the loading desk, finishing up the manifest.", null));
  assert.equal(e instanceof Refused && e.code, "certified");
  await assert.rejects(
    db.query("insert into errata (transcript_id,page,line,original,replacement,kind) values ('okafor',14,2,'x','y','typo')"),
    /certified/,
  );
  await db.close();
});

test("the HTTP API files, decides and certifies", async () => {
  const app = await buildApp();
  const bad = await app.inject({ method: "POST", url: "/api/transcripts/okafor/errata", payload: { page: 14, line: 6, replacement: "Yes, I did inspect it." } });
  assert.equal(bad.statusCode, 422);
  const ok = await app.inject({ method: "POST", url: "/api/transcripts/okafor/errata", payload: { page: 14, line: 6, replacement: "Yes, I did inspect it.", reason: "I misheard the question." } });
  assert.equal(ok.statusCode, 201);
  const id = ok.json().id;
  assert.equal((await app.inject({ method: "POST", url: "/api/transcripts/okafor/certify" })).statusCode, 409);
  assert.equal((await app.inject({ method: "POST", url: `/api/errata/${id}/decision`, payload: { decision: "accept" } })).statusCode, 200);
  assert.equal((await app.inject({ method: "POST", url: "/api/transcripts/okafor/certify" })).statusCode, 200);
  assert.equal((await app.inject({ url: "/health" })).statusCode, 200);
  await app.close();
});

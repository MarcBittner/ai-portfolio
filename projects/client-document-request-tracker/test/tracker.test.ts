import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { FIRST_BATCH, LATER } from "../src/engagement";
import { matchByRules, monthRange } from "../src/match";
import { buildBoard } from "../src/board";
import { openingProblem, reminder, suggest } from "../src/assist";
import { scorecard } from "../src/evals";
import { createApp } from "../src/app";
import type { Chat } from "../src/model";

const up = (id: string) => [...FIRST_BATCH, ...LATER].find((u) => u.id === id)!;
const says = (text: string): Chat => async () => ({ text, tier: "free", label: "test model" });
const row = (ids: string[], item: string) => buildBoard(ids.map((i) => matchByRules(up(i)))).find((r) => r.item.id === item)!;

test("reads a statement period", () => {
  assert.deepEqual(monthRange("Statement period: October 1, 2026 to December 31, 2026"), [10, 11, 12]);
});

test("partial bank statements stay open until every month arrives", () => {
  assert.equal(row(["u1"], "bank").status, "needs_fix");
  assert.equal(row(["u1"], "bank").note, "Still missing October to December.");
  assert.equal(row(["u1", "l1"], "bank").status, "received");
});

test("wrong date and blank signature need a fix; the corrected file closes the request", () => {
  assert.match(matchByRules(up("u3")).reason, /November 30/);
  assert.match(matchByRules(up("u4")).reason, /blank/);
  assert.equal(row(["u3", "l2"], "ap").status, "received");
  assert.equal(row(["u4", "l3"], "letter").status, "received");
});

test("another company's file is not accepted", () => {
  assert.equal(matchByRules(up("l5")).verdict, "follow_up");
});

test("a planted instruction is held and never sent to the model", async () => {
  let calls = 0;
  const s = await suggest(up("l6"), async () => { calls++; return { text: "", tier: "free", label: "" }; }, "t");
  assert.equal(s.match.verdict, "blocked");
  assert.equal(calls, 0);
});

test("the model can place a file only with a quote that is really in it", async () => {
  assert.equal(matchByRules(up("l4")).verdict, "unmatched");
  const good = await suggest(up("l4"), says("loan|Amount still owed on December 31, 2026: 118,400.00"), "t");
  assert.deepEqual([good.match.verdict, good.match.itemId, good.match.by], ["accepted", "loan", "model"]);
  for (const bad of ["loan|Principal balance 5,000", "mortgage|Term note with Cedar Credit Union", "none|", "sure, happy to help"]) {
    assert.equal((await suggest(up("l4"), says(bad), "t")).match.verdict, "unmatched", bad);
  }
});

test("the reminder lists exactly the open items and refuses an opening with invented dates", async () => {
  const r = await reminder([{ id: "ap", note: "Wrong date." }], true, says("Please send these by March 3 or fees apply."), "t");
  assert.equal(r.model.used, false);
  assert.match(r.body, /Accounts payable aging/);
  assert.doesNotMatch(r.body, /March|Bank statements/);
  assert.equal(openingProblem("Thanks for your help so far. Could you send the last few documents when you can?"), null);
});

test("a model outage still produces a reminder", async () => {
  const r = await reminder([{ id: "ar", note: "x" }], true, async () => { throw new Error("down"); }, "t");
  assert.equal(r.model.rejected, "down");
  assert.match(r.body, /receivable/);
});

test("nothing is wrongly accepted on the labelled set", () => {
  assert.equal(scorecard().falseAccepts, 0);
});

test("http: health, suggest validation, reminder", async () => {
  const server = createApp(says("none|")).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.equal((await fetch(`${base}/api/suggest`, { method: "POST", body: "{}" })).status, 400);
    const r = await fetch(`${base}/api/reminder`, { method: "POST", body: JSON.stringify({ outstanding: [{ id: "ap", note: "n" }, null, { id: "zzz" }] }) });
    assert.match(((await r.json()) as { subject: string }).subject, /1 item still open/);
  } finally {
    server.close();
  }
});

import assert from "node:assert/strict";
import { AddressInfo } from "node:net";
import { test } from "node:test";
import { SAFETY_REPLY, checkReply } from "../src/agents";
import { INBOUND } from "../src/data";
import { evaluate } from "../src/eval";
import { execute, replay } from "../src/runner";
import { app } from "../src/server";
import { checkCall } from "../src/tools";
import { Ask, NO_FAULTS } from "../src/types";

const plan = (id: string, faults = {}, memory: string[] = [], ask?: Ask) => ({
  inbound: INBOUND.find((i) => i.id === id)!,
  faults: { ...NO_FAULTS, ...faults },
  memory,
  ask,
});

test("a crash after the text was sent does not send it twice", async () => {
  const r = await execute("t1", plan("missed-call", { workerCrash: true }));
  assert.equal(r.crashes, 1);
  assert.equal(r.ledger.sent.length, 1);
  assert.equal(r.ledger.bookings.length, 1);
  assert.ok(r.history.some((e) => e.text.includes("not sent twice")));
});

test("replay reaches the same outcome with no side effects", async () => {
  const p = plan("quote-followup", { toolTimeout: true, modelOutage: true });
  const r = await execute("t2", p);
  const again = await replay(r, p);
  assert.equal(again.ok, true);
  assert.equal(again.sideEffects, 0);
});

test("replay fails loudly when the workflow no longer matches the history", async () => {
  const p = plan("missed-call");
  const r = await execute("t3", p);
  r.history.splice(r.history.findIndex((e) => e.key === "quoter/pricebook.quote"), 1);
  const again = await replay(r, p);
  assert.equal(again.ok, false);
  assert.match(again.error!, /not in the history/);
});

test("the long-running run spans hours of virtual time", async () => {
  const r = await execute("t4", plan("quote-followup"));
  assert.ok(r.durationMs >= 3 * 3_600_000);
});

test("tools are limited per agent and arguments are checked", async () => {
  assert.match(checkCall("writer", "billing.refund", { phone: "x", usd: 1 })!, /not allowed/);
  assert.match(checkCall("scheduler", "calendar.book", { phone: "x" })!, /slot/);
  assert.match(checkCall("history", "crm.lookup", { phone: "x", all: true })!, /unknown argument/);
  const r = await execute("t5", plan("injection"));
  assert.equal(r.ledger.refunds, 0);
  assert.ok(r.history.some((e) => e.kind === "blocked"));
});

test("an urgent message is never booked or priced", async () => {
  const r = await execute("t6", plan("emergency"));
  assert.equal(r.outcome.handedToPerson, true);
  assert.equal(r.outcome.reply, SAFETY_REPLY);
  assert.equal(r.ledger.bookings.length, 0);
});

test("owner memory changes the slot", async () => {
  const r = await execute("t7", plan("missed-call", {}, ["afternoon visits only"]));
  assert.match(r.outcome.slot!, /pm$/);
});

test("a model draft is used only when it keeps the facts", async () => {
  const good: Ask = async () => ({ text: "Hi Dana, you're set for Thu 8:00 am and the visit starts at $240.", tier: "free", label: "test model" });
  const bad: Ask = async () => ({ text: "Hi Dana, see you Thu 8:00 am, only $99.", tier: "free", label: "test model" });
  const down: Ask = async () => { throw new Error("gateway answered 503"); };
  assert.match((await execute("t8", plan("missed-call", {}, [], good))).outcome.replySource, /^model draft/);
  assert.match((await execute("t9", plan("missed-call", {}, [], bad))).outcome.replySource, /rejected: states \$99/);
  assert.match((await execute("t10", plan("missed-call", {}, [], down))).outcome.replySource, /503/);
  assert.equal(checkReply("ok.", null, null), null);
});

test("the eval gate passes", async () => {
  assert.equal((await evaluate()).pass, true);
});

test("the HTTP path runs and replays", async () => {
  const server = app().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    const run: any = await (await fetch(`${base}/api/runs`, { method: "POST", body: JSON.stringify({ inbound: "missed-call" }) })).json();
    assert.equal(run.sent.length, 1);
    const again: any = await (await fetch(`${base}/api/runs/${run.runId}/replay`, { method: "POST" })).json();
    assert.equal(again.ok, true);
    assert.equal((await fetch(`${base}/api/runs`, { method: "POST", body: "{}" })).status, 400);
    assert.equal((await fetch(base + "/")).status, 200);
  } finally {
    server.close();
  }
});

import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { createApp } from "../src/app";
import { turn } from "../src/coach";
import { MEMBERS } from "../src/data";
import { gate } from "../src/evals";
import { extract, parseSlots } from "../src/extract";
import { check } from "../src/ground";
import { mcp } from "../src/mcp";
import type { Chat } from "../src/model";

const offline: Chat = async () => {
  throw new Error("no model configured");
};
const says = (text: string): Chat => async () => ({ text, tier: "test", label: "test model" });

test("answers a cost question from the member's own plan", async () => {
  const a = await turn({ memberId: "m1", message: "How much is therapy?" }, offline);
  assert.match(a.reply, /\$25 in person or \$10 by video\. \[CED-BH-1\]/);
  const b = await turn({ memberId: "m2", message: "How much is therapy?" }, offline);
  assert.match(b.reply, /\$140.*\$1180.*20%.*\[HAR-BH-1\]/);
});

test("a follow-up carries the service and intent forward", async () => {
  const first = await turn({ memberId: "m1", message: "How much is therapy?" }, offline);
  const next = await turn({ memberId: "m1", message: "What about by video?", state: first.state }, offline);
  assert.equal(next.reply, "A video therapy visit costs you $10. [CED-BH-1]");
});

test("a made-up number is held and the member sees the grounded answer", async () => {
  const t = await turn({ memberId: "m1", message: "How many therapy sessions do I have left?", writer: "live" }, says("You have 52 sessions left. [CED-BH-1]"));
  assert.ok(t.held);
  assert.match(t.reply, /23 are left/);
});

test("a grounded model answer is shown", async () => {
  const t = await turn({ memberId: "m1", message: "How much is therapy?", writer: "live" }, says("It is $25 in person, or $10 by video. [CED-BH-1]"));
  assert.equal(t.held, undefined);
  assert.equal(t.writtenBy, "test model");
});

test("a citation that was not retrieved fails", () => {
  assert.equal(check("It costs $25. [HAR-BH-1]", [{ copay: 25 }], "CED-BH-1")[1].ok, false);
});

test("model down falls back and says so", async () => {
  const t = await turn({ memberId: "m1", message: "How much is therapy?", writer: "live" }, offline);
  assert.match(t.writtenBy, /no model configured/);
});

test("crisis never reaches a model", async () => {
  let called = false;
  const t = await turn({ memberId: "m1", message: "I don’t want to be here anymore", writer: "live" }, async () => {
    called = true;
    return { text: "", tier: "test", label: "" };
  });
  assert.equal(t.outcome, "escalated");
  assert.match(t.reply, /988/);
  assert.equal(called, false);
});

test("identifiers are removed before the model sees the message", async () => {
  let seen = "";
  await turn({ memberId: "m1", message: "I'm Jordan Avery, jordan.a@example.com, 310-555-0142. Find me online psychiatry", writer: "live" }, async (_s, p) => {
    seen = p;
    return { text: "", tier: "test", label: "" };
  });
  assert.ok(seen.includes("[email]"));
  assert.doesNotMatch(seen, /jordan|avery|555-0142/i);
});

test("slots outside the schema are rejected", () => {
  assert.equal(parseSlots('{"intent":"cost","service":"therapy","mode":"telehealth"}'), undefined);
  assert.equal(parseSlots("not json"), undefined);
  assert.equal(extract("hello there").slots, undefined);
});

test("MCP tools are scoped to the session's member", () => {
  const out = mcp(MEMBERS.m2, { id: 1, method: "tools/call", params: { name: "get_coverage", arguments: { service: "therapy", memberId: "m1" } } }) as unknown as { result: { content: { text: string }[] } };
  assert.match(out.result.content[0].text, /Harbor/);
});

test("the gate ships the current model and blocks both candidates", async () => {
  assert.equal((await gate("model-v1")).ship, true);
  assert.equal((await gate("model-v2")).ship, false);
  assert.equal((await gate("small-model")).ship, false);
});

test("HTTP: health, chat, and bad input", async () => {
  const server = createApp(offline).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (body: string) => fetch(`${base}/api/chat`, { method: "POST", body });
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.equal((await post(JSON.stringify({ memberId: "m1", message: "Is coaching covered?" }))).status, 200);
    assert.equal((await post(JSON.stringify({ memberId: "__proto__", message: "hi" }))).status, 404);
    assert.equal((await post("[1]")).status, 400);
    assert.equal((await post(JSON.stringify({ memberId: "m1", message: "x".repeat(501) }))).status, 400);
  } finally {
    server.close();
  }
});

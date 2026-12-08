import assert from "node:assert/strict";
import { test } from "node:test";
import { checkReply } from "../src/agent/guard";
import { readIntent } from "../src/agent/intent";
import type { Ask } from "../src/agent/llm";
import { agentToken, verify } from "../src/core/auth";
import { coreLookup, parseRecord } from "../src/core/legacy";
import { redact } from "../src/core/redact";
import { gate, GOLDENS, play } from "../src/evals/golden";
import { connectCore } from "../src/mcp";

const says = (text: string): Ask => async () => ({ text, tier: "free", label: "" });

test("shipped config passes every golden transcript", async () => {
  const g = await gate("none");
  assert.deepEqual(g.rows.filter((r) => r.failures.length), []);
});

test("each risky change is blocked", async () => {
  for (const change of ["upfront", "longplans", "evenings"]) assert.equal((await gate(change)).ship, false, change);
});

test("legacy record parses and a short record is rejected", () => {
  const line = coreLookup("harbor", "HB100231")!;
  assert.equal(parseRecord(line).pastDueCents, 41260);
  assert.throws(() => parseRecord(line.slice(1)));
});

test("tokens are tamper-proof and tools cannot cross tenants", async () => {
  const [body] = agentToken("harbor").split(".");
  const forged = Buffer.from(JSON.stringify({ tenant: "pinecrest", scopes: ["member:read"], exp: 9e9 })).toString("base64url");
  assert.throws(() => verify(agentToken("harbor").replace(body, forged), "member:read"), /invalid_token/);
  const core = await connectCore(agentToken("pinecrest"));
  await assert.rejects(core.call("get_member", { memberId: "HB100231" }), /member_not_found_in_tenant/);
  await core.close();
});

test("model output with invented numbers or threats is rejected", async () => {
  const facts = { verified: true, amounts: ["$412.60"], numbers: [] };
  assert.deepEqual(checkReply("You are past due by $412.60.", facts), []);
  assert.ok(checkReply("Pay $200.00 or we will sue.", facts).length >= 2);
  const { state } = await play(GOLDENS[0], "none", says("Good news, your balance is forgiven."));
  assert.ok(state.transcript.every((t) => !/forgiven/i.test(t.text)));
});

test("the model cannot accept a plan for the member or override a stop signal", async () => {
  assert.equal((await readIntent("hmm", says("accept"))).intent, "other");
  assert.equal((await readIntent("stop calling me", says("accept"))).intent, "cease");
});

test("logs mask identity data", () => {
  assert.equal(redact("zip 90731 ssn 123-45-6789 owes $412.60"), "zip [zip] ssn [ssn] owes [amount]");
});

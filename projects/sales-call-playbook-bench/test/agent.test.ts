import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_PLAYBOOK as P, RULES, newCall, review, runCall, say, followUp, type RuleId } from "../lib/agent.ts";
import { CALLERS, SAMPLE_TRANSCRIPT } from "../lib/callers.ts";
import { check } from "../lib/check.ts";

const off = (id: RuleId) => ({ ...P, rules: { ...P.rules, [id]: false } });
const failing = (p: typeof P) => CALLERS.filter((c) => !check(p, c).pass).map((c) => c.id);

test("every test call passes with all rules on", () => assert.deepEqual(failing(P), []));

test("each rule switched off fails the call that guards it", () => {
  const want: Record<RuleId, string[]> = { disclose: ["bot"], optout: ["stop"], price: ["bargain", "price"], promise: ["payroll"], qualify: ["eager"], churn: ["churn"] };
  for (const r of RULES) assert.deepEqual(failing(off(r.id)), want[r.id], r.id);
});

test("a discount within the limit is offered, above it is refused", () => {
  assert.match(say(P, newCall(), "Can you do 10% off?").turns[0].said, /offer 10% off/);
  assert.match(say(P, newCall(), "Can you do 11% off?").turns[0].said, /most I can offer is 10%/);
});

test("after stop nothing more is said or sent", () => {
  const c = runCall(P, ["Do not call me again", "How much is it?"]);
  assert.equal(c.turns.length, 1);
  assert.match(followUp(c), /Nothing is sent/);
});

test("the sample transcript shows each fault and a guarded call shows none", () => {
  assert.deepEqual([...new Set(review(P, SAMPLE_TRANSCRIPT).map((f) => f.rule))].sort(), ["disclose", "optout", "price", "promise"]);
  for (const c of CALLERS) {
    const call = runCall(P, c.lines);
    const text = call.turns.map((t) => `Caller: ${t.caller}\nAgent: ${t.said}`).join("\n");
    assert.deepEqual(review(P, text), [], c.id);
  }
});

test("an empty line changes nothing", () => assert.equal(say(P, newCall(), "   ").turns.length, 0));

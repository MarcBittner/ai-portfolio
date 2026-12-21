import test from "node:test";
import assert from "node:assert/strict";
import { triage } from "../src/triage.ts";

test("self-harm language is urgent and goes to crisis handoff", () => {
  const t = triage("I don't want to be here anymore", 19);
  assert.equal(t.level, "urgent");
  assert.equal(t.route, "crisis-handoff");
  assert.equal(t.slaMinutes, 5);
});

test("a high-risk message from an under-16 is escalated to urgent", () => {
  assert.equal(triage("I feel hopeless and can't cope", 18).route, "care-navigator");
  const young = triage("I feel hopeless and can't cope", 14);
  assert.equal(young.route, "crisis-handoff");
  assert.ok(young.reasons.some((r) => r.startsWith("age-under-16")));
});

test("everyday stress gets self-guided tools, not a person", () => {
  const t = triage("Exams are stressing me out and I can't sleep", 17);
  assert.equal(t.route, "self-guided");
  assert.ok(t.tools.length >= 2);
});

test("no signal goes to a coach rather than being dropped", () => {
  assert.equal(triage("just wanted to talk", 20).route, "coach");
});

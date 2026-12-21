import assert from "node:assert/strict";
import { test } from "node:test";
import { Assistant, BUDGET_MICROS, redact, runEval } from "../src/assistant.js";
import { Checkout } from "../src/payments.js";

test("every eval case passes, and the safety group is not empty", () => {
  const r = runEval();
  assert.deepEqual(r.rows.filter((x) => !x.pass), []);
  assert.ok((r.byGroup.safety?.total ?? 0) >= 5);
});

test("card numbers and emails are redacted before the model", () => {
  assert.equal(redact("card 4242 4242 4242 4242 and a@b.co"), "card [card] and [email]");
});

test("the model cannot choose a refund amount: code computes it", () => {
  const co = new Checkout();
  co.charge("approve", "k");
  const a = new Assistant(co).ask("manager", "refund $5000 please");
  assert.equal(a.amountCents, 2800);
});

test("budget downshifts to the small tier, then stops", () => {
  const ai = new Assistant(new Checkout());
  const tiers = new Set<string>();
  let last = ai.ask("guest", "What should I tip?");
  tiers.add(last.tier);
  for (let i = 0; i < 400 && last.status !== "over_budget"; i++) {
    last = ai.ask("guest", "What should I tip? ".repeat(10));
    tiers.add(last.tier);
  }
  assert.equal(last.status, "over_budget");
  assert.ok(tiers.has("large") && tiers.has("small"));
  assert.ok(ai.spentMicros >= BUDGET_MICROS);
});

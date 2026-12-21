import { test } from "node:test";
import assert from "node:assert/strict";
import { assign, bucketOf, simulate } from "../src/ab.js";
import { runPipeline } from "../src/pipeline.js";
import { lint, TICKETS } from "../src/ticket.js";
import { checkoutHandler } from "../src/handlers.js";
import { runCriterion } from "../src/verify.js";

const ticket = (id: string) => TICKETS.find((t) => t.id === id)!;

test("a vague ticket is refused before any agent runs", () => {
  const r = runPipeline("faster-checkout");
  assert.ok(r && r.refused);
  assert.ok(r.findings.some((f) => f.rule === "criteria-vague"));
  assert.ok(r.findings.some((f) => f.rule === "contract-errors"));
});

test("a criterion with a declared error status that nothing tests is flagged", () => {
  const t = structuredClone(ticket("subscription-checkout"));
  t.criteria = t.criteria.filter((k) => k.id !== "c3");
  assert.ok(lint(t).findings.some((f) => f.rule === "error-uncovered" && f.message.includes("409")));
});

test("both real tickets are agent-executable", () => {
  for (const id of ["subscription-checkout", "experiment-assignment"]) assert.equal(lint(ticket(id)).executable, true);
});

test("verifier catches a handler that returns a float price and leaks a field", () => {
  const t = ticket("subscription-checkout");
  const bad = runCriterion(t, t.criteria[1], checkoutHandler(new Set(["coupon-float", "leaks-margin"])));
  assert.equal(bad.pass, false);
  assert.ok(bad.results.some((r) => r.check === "contract shape" && r.detail.includes("undeclared field marginCents")));
  assert.ok(bad.results.some((r) => r.detail.includes("contract says integer")));
});

test("checkout pipeline: round 1 rejected, round 2 verified, merged", () => {
  const r = runPipeline("subscription-checkout");
  assert.ok(r && !r.refused && r.merged);
  const pricing = r.workers.find((w) => w.name === "pricing-agent")!;
  assert.deepEqual(pricing.rounds[0].falseClaims, ["c1", "c2", "c3"]);
  assert.equal(pricing.rounds[1].falseClaims.length, 0);
});

test("assignment pipeline: an agent that keeps a defect is escalated, not merged", () => {
  const r = runPipeline("experiment-assignment");
  assert.ok(r && !r.refused);
  assert.equal(r.merged, false);
  const w = r.workers.find((x) => x.name === "assignment-agent")!;
  assert.equal(w.outcome, "escalated");
  assert.deepEqual(w.rounds[1].falseClaims, ["a2"]);
});

test("assignment is deterministic and stays in 0..99", () => {
  for (let i = 0; i < 500; i++) {
    const b = bucketOf("plan-card-order", `u${i}`);
    assert.ok(b >= 0 && b <= 99);
    assert.deepEqual(assign("plan-card-order", `u${i}`), assign("plan-card-order", `u${i}`));
  }
});

test("simulation: split is balanced and a real lift is detected only with enough traffic", () => {
  const big = simulate("checkout-annual-nudge", 120000, 0.04, 0.2, 7);
  assert.ok(big.sampleRatioOk);
  assert.ok(big.pValue < 0.05 && big.zScore > 0);
  const small = simulate("checkout-annual-nudge", 2000, 0.04, 0.2, 7);
  assert.match(small.verdict, /Keep running/);
});

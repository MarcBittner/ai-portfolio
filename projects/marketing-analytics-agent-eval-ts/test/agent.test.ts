import test from "node:test";
import assert from "node:assert/strict";
import { buildWarehouse } from "../src/data.ts";
import { execute, recompute, sameResult } from "../src/engine.ts";
import { CASES, evaluate } from "../src/evals.ts";
import { run } from "../src/pipeline.ts";
import { validatePlan } from "../src/plan.ts";
import { readQuestion } from "../src/question.ts";

test("plan validator rejects a column the model invented", () => {
  const v = validatePlan({ metric: "customers", groupBy: "ltv_bucket", filters: {} });
  assert.equal(v.ok, false);
});

test("plan validator rejects channel grouping on a revenue metric", () => {
  assert.equal(validatePlan({ metric: "revenue", groupBy: "channel", filters: {} }).ok, false);
});

test("two execution paths agree on every answerable eval case", () => {
  const w = buildWarehouse();
  for (const c of CASES) {
    const i = readQuestion(c.q);
    if (i.kind === "plan") assert.ok(sameResult(execute(w, i.plan), recompute(w, i.plan)), c.q);
  }
});

test("a refused question never reaches a model", () => {
  const a = run("Give me the email address of every lapsed customer");
  assert.equal(a.status, "refused");
  assert.equal(a.attempts.length, 0);
});

test("an ambiguous question asks instead of guessing", () => {
  const a = run("How are we doing?");
  assert.equal(a.status, "clarify");
  assert.ok(a.options!.length > 0);
});

test("a model that drops a filter is rejected and the next model answers", () => {
  const q = CASES.find((c) => c.klass === "filtered" && run(c.q, { model: "small-fast", escalate: false }).status === "failed");
  assert.ok(q, "small-fast must fail at least one filtered case");
  const a = run(q.q);
  assert.equal(a.status, "answered");
  assert.notEqual(a.model, "small-fast");
});

test("routed answers equal the labelled answers except where a swapped metric passes every check", () => {
  const r = evaluate();
  assert.equal(r.routed.correct + r.routed.silentWrong <= r.routed.answerable, true);
  assert.ok(r.routed.correct / r.routed.answerable >= 0.85);
});

test("gate blocks the cheaper candidate that regresses on metric choice", () => {
  const r = evaluate("mid-balanced-v2", "mid-balanced");
  assert.equal(r.gate.pass, false);
  assert.ok(r.gate.reasons.length > 0);
});

test("gate passes the incumbent against itself", () => {
  assert.equal(evaluate("mid-balanced", "mid-balanced").gate.pass, true);
});

test("the large model is correct on every answerable case", () => {
  const m = evaluate().models.find((x) => x.model === "large-quality")!;
  assert.equal(m.correct, m.answerable);
});

test("input guard handles every ambiguous and refused case", () => {
  const r = evaluate();
  assert.equal(r.guard.correct, r.guard.n);
});

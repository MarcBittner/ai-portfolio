import assert from "node:assert/strict";
import { test } from "node:test";
import type { Claim } from "../src/agents.ts";
import { planQuestion, verifyClaims } from "../src/agents.ts";
import { CORPUS } from "../src/corpus.ts";
import { runEval } from "../src/eval.ts";
import { grounded, narrate } from "../src/llm.ts";
import { buildModel } from "../src/model.ts";
import { ApprovalError, decideApproval, runQuestion } from "../src/orchestrator.ts";
import { hybridRetrieve, queryTerms } from "../src/retrieval.ts";

delete process.env.LLM_GATEWAY_URL;

const model = buildModel();

test("corpus parses into symbols, tables and a call graph", () => {
  assert.equal(model.files.size, 11);
  const rule = model.procedureRules.find((r) => r.code === "99213");
  assert.ok(rule);
  assert.equal(rule.description, "OFFICE_VISIT");
  assert.equal(rule.priorAuth, false);
  const j1100 = model.procedureRules.find((r) => r.code === "J1100");
  assert.ok(j1100);
  assert.equal(j1100.priorAuth, true);
  const fee = model.fees.find((f) => f.code === "99213");
  assert.equal(fee?.feeCents, 12500);
  assert.ok(model.callers.get("resetDeductible")?.some((c) => c.caller === "runRollover" && c.file === "ops/PolicyYearRollover.java"));
  assert.ok(model.callers.get("requiresPriorAuth")?.some((c) => c.caller === "adjudicate"));
  assert.ok(model.callees.get("checkCoverage")?.some((c) => c.name === "callRemote"));
});

test("planner picks a pattern per intent", () => {
  assert.equal(planQuestion(model, "Where is the out-of-network penalty calculated?").patternId, "retrieve-verify-answer");
  const lookup = planQuestion(model, "Is procedure 99213 covered, and what is its fee?");
  assert.equal(lookup.patternId, "table-lookup");
  assert.equal(lookup.procedureCode, "99213");
  const impact = planQuestion(model, "If we change how the deductible resets at the policy year boundary, what else is affected?");
  assert.equal(impact.patternId, "impact-analysis");
  assert.equal(impact.targetSymbol, "resetDeductible");
});

test("hybrid retrieval ranks both sources for the two-part question", () => {
  const r = hybridRetrieve(model, "Where is the out-of-network penalty calculated, and which rule decides whether prior authorization is required?");
  const symbols = r.hits.slice(0, 5).map((h) => h.chunk.symbol);
  assert.ok(symbols.includes("applyNetworkPenalty"), `top symbols: ${symbols.join(", ")}`);
  assert.ok(symbols.includes("requiresPriorAuth"), `top symbols: ${symbols.join(", ")}`);
  assert.ok(r.hits[0].score >= r.hits[r.hits.length - 1].score);
});

test("retrieval finds nothing for an unrelated question", () => {
  const r = hybridRetrieve(model, "What is the refund policy for cancelled gym memberships?");
  assert.equal(r.hits.length, 0);
  assert.deepEqual(queryTerms("What is the refund policy for cancelled gym memberships?"), ["refund", "cancelled", "gym", "membership"]);
});

test("verifier rejects a claim whose cited line does not hold its anchor", () => {
  const good: Claim = {
    id: "c1",
    kind: "definition",
    text: "applyNetworkPenalty",
    citations: [{ file: "claims/AdjudicationEngine.java", line: 32 }],
    tokens: ["applyNetworkPenalty"],
  };
  const bad: Claim = {
    id: "c2",
    kind: "definition",
    text: "applyNetworkPenalty",
    citations: [{ file: "claims/AdjudicationEngine.java", line: 12 }],
    tokens: ["applyNetworkPenalty"],
  };
  const missing: Claim = { id: "c3", kind: "definition", text: "x", citations: [{ file: "nope.java", line: 1 }], tokens: ["x"] };
  const out: Claim = { id: "c4", kind: "definition", text: "x", citations: [{ file: "claims/AdjudicationEngine.java", line: 999 }], tokens: ["x"] };
  const noToken: Claim = { id: "c5", kind: "definition", text: "x", citations: [{ file: "claims/AdjudicationEngine.java", line: 34 }], tokens: [] };
  const res = verifyClaims(model, [good, bad, missing, out, noToken]);
  assert.deepEqual(res.verified.map((c) => c.id), ["c1"]);
  assert.equal(res.rejected.length, 4);
  assert.equal(res.citationsTotal, 5);
  assert.equal(res.citationsOk, 1);
});

test("explain run answers with verified, traceable claims", async () => {
  const run = await runQuestion("Where is the out-of-network penalty calculated, and which rule decides whether prior authorization is required?", { model, narrate: false });
  assert.equal(run.pattern.id, "retrieve-verify-answer");
  assert.equal(run.answer.status, "grounded");
  assert.equal(run.rejected.length, 0);
  assert.ok(run.verified.length >= 2);
  for (const c of run.verified) {
    assert.ok(c.citations.length > 0);
    for (const cite of c.citations) assert.ok(cite.line >= 1);
  }
  assert.ok(run.citations.some((c) => c.file === "claims/AdjudicationEngine.java" && c.code.includes("applyNetworkPenalty")));
  assert.ok(run.citations.some((c) => c.file === "rules/RuleTable.java" && c.code.toLowerCase().includes("priorauth")));
  assert.deepEqual(run.trace.map((t) => t.id), ["plan", "retrieve", "gather", "verify", "answer"]);
});

test("timeout question cites the retry loop and the unknown coverage fallback", async () => {
  const run = await runQuestion("What happens when the eligibility service times out?", { model, narrate: false });
  assert.equal(run.answer.status, "grounded");
  assert.equal(run.rejected.length, 0);
  assert.ok(run.citations.some((c) => c.code.includes("EligibilityTimeoutException")));
  assert.ok(run.citations.some((c) => c.code.includes("Coverage.unknown")));
});

test("table lookup uses structured tools for a procedure code", async () => {
  const r99213 = await runQuestion("Is procedure 99213 covered, and what is its fee?", { model, narrate: false });
  assert.equal(r99213.pattern.id, "table-lookup");
  assert.ok(r99213.toolCalls.some((c) => c.tool === "lookup_procedure_rule" && c.ok));
  assert.ok(r99213.toolCalls.some((c) => c.tool === "lookup_fee" && c.ok));
  assert.equal(r99213.rejected.length, 0);
  assert.ok(r99213.answer.text.includes("12500 cents") || r99213.verified.some((c) => c.text.includes("$125.00")));
  assert.ok(r99213.verified.some((c) => c.text.includes("excluded no")));

  const rj = await runQuestion("Does procedure J1100 require prior authorization, and what is its fee?", { model, narrate: false });
  assert.equal(rj.answer.status, "grounded");
  assert.ok(rj.verified.some((c) => c.text.includes("prior authorization required")));
  assert.ok(rj.verified.some((c) => c.kind === "enforcement" && c.text.includes("requiresPriorAuth")));
});

test("impact pattern expands the call graph and waits for a named approver", async () => {
  const run = await runQuestion("If we change how the deductible resets at the policy year boundary, what else is affected?", { model, narrate: false });
  assert.equal(run.pattern.id, "impact-analysis");
  assert.equal(run.answer.status, "grounded");
  assert.ok(run.citations.some((c) => c.file === "claims/DeductibleLedger.java" && c.code.includes("resetDeductible")));
  assert.ok(run.citations.some((c) => c.file === "ops/PolicyYearRollover.java" && c.code.includes("resetDeductible")));
  assert.ok(run.citations.some((c) => c.file === "claims/AdjudicationEngine.java"));
  assert.ok(run.approval);
  assert.equal(run.approval.status, "pending");
  assert.ok(run.approval.plan.length >= 3);
  assert.equal(run.audit.length, 1);
  assert.throws(() => decideApproval(run, "   ", "approve"), ApprovalError);
  const approval = decideApproval(run, "Dana Reviewer", "approve");
  assert.equal(approval.status, "approved");
  assert.equal(approval.approver, "Dana Reviewer");
  assert.equal(run.audit.length, 2);
  assert.notEqual(run.audit[0].hash, run.audit[1].hash);
  assert.throws(() => decideApproval(run, "Someone Else", "reject"), ApprovalError);
});

test("unsupported question is declined, not answered", async () => {
  const run = await runQuestion("What is the refund policy for cancelled gym memberships?", { model, narrate: false });
  assert.equal(run.answer.status, "insufficient_evidence");
  assert.equal(run.verified.length, 0);
  assert.equal(run.claims.length, 0);
  assert.equal(run.approval, null);
  assert.ok(run.answer.text.toLowerCase().includes("no verified evidence"));
});

test("model narration must stay inside the verified claims", async () => {
  assert.equal(grounded("The penalty is 70 percent.", "allowed at 70 percent"), true);
  assert.equal(grounded("The penalty is 80 percent.", "allowed at 70 percent"), false);
  assert.equal(grounded("", "facts"), false);
  const reply = await narrate("q", ["allowed at 70 percent"], "template");
  assert.equal(reply.text, "template");
  assert.equal(reply.modelUsed, false);
  assert.equal(reply.tier, "offline");
});

test("eval gate passes on the healthy index and fails on a stale index", async () => {
  const ok = await runEval({ model });
  assert.equal(ok.gate.pass, true, JSON.stringify(ok.gate.checks));
  assert.equal(ok.summary.groundedness, 1);
  assert.equal(ok.summary.traceability, 1);
  assert.equal(ok.summary.refusal, 1);
  assert.ok(ok.summary.evidenceRecall >= 0.85);

  const degraded = await runEval({ degraded: "stale-index" });
  assert.equal(degraded.gate.pass, false);
  const failed = degraded.gate.checks.filter((c) => !c.pass).map((c) => c.metric);
  assert.ok(failed.includes("groundedness"), `failed: ${failed.join(", ")}`);
  assert.ok(failed.includes("traceability"), `failed: ${failed.join(", ")}`);
  assert.ok(failed.includes("evidence-recall"), `failed: ${failed.join(", ")}`);
});

test("stale index still reads the real files through tools, so the verifier is what catches it", () => {
  const stale = buildModel(CORPUS, 3);
  const normal = buildModel();
  const staleChunk = stale.chunks.find((c) => c.symbol === "applyNetworkPenalty")!;
  const realChunk = normal.chunks.find((c) => c.symbol === "applyNetworkPenalty")!;
  assert.equal(staleChunk.startLine, realChunk.startLine + 3);
  assert.equal(staleChunk.text, realChunk.text);
});

test("table lookup never shows a model paraphrase of a yes/no flag", async () => {
  const { createServer } = await import("node:http");
  const gw = createServer((_q, res) => {
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify({ choices: [{ message: { content: "Procedure 99213 is not covered as it is excluded in 12500 cents." } }], x_tier: "free", x_label: "stub" }));
  });
  await new Promise<void>((r) => gw.listen(0, r));
  const port = (gw.address() as { port: number }).port;
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${port}`;
  try {
    const r = await runQuestion("Is procedure 99213 covered, and what is its fee?", { model });
    assert.ok(!r.answer.text.includes("not covered"));
    assert.ok(r.answer.text.includes("excluded no"));
  } finally {
    delete process.env.LLM_GATEWAY_URL;
    gw.close();
  }
});

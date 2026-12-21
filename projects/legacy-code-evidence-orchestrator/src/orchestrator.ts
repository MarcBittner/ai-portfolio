import { createHash, randomUUID } from "node:crypto";
import type { Claim, Plan, RejectedClaim, TraceStep } from "./agents.ts";
import { planQuestion, runRetrievalAgent, runTracerAgent, verifyClaims } from "./agents.ts";
import type { CodeModel } from "./model.ts";
import { buildModel } from "./model.ts";
import { narrate } from "./llm.ts";

export interface PatternStep {
  id: string;
  title: string;
  agent: string;
  dependsOn: string[];
  tools?: string[];
  gate?: "human";
}

export interface PatternDef {
  id: string;
  name: string;
  description: string;
  steps: PatternStep[];
}

export const PATTERNS: PatternDef[] = [
  {
    id: "retrieve-verify-answer",
    name: "Retrieve, verify, answer",
    description: "Plan, rank evidence across the repository, build claims with tools, verify each citation against the real line, then answer.",
    steps: [
      { id: "plan", title: "Plan the question", agent: "planner-agent", dependsOn: [] },
      { id: "retrieve", title: "Hybrid retrieval and rerank", agent: "retrieval-agent", dependsOn: ["plan"] },
      { id: "gather", title: "Evidence gathering", agent: "tracer-agent", dependsOn: ["retrieve"], tools: ["find_symbol", "find_callers", "read_lines", "search_code"] },
      { id: "verify", title: "Verify every citation", agent: "verifier-agent", dependsOn: ["gather"] },
      { id: "answer", title: "Answer from verified claims", agent: "narrator-agent", dependsOn: ["verify"] },
    ],
  },
  {
    id: "impact-analysis",
    name: "Impact analysis with approval",
    description: "Find the symbol the change touches, expand callers, callees and shared-state siblings with tools, verify, then hold the change plan for a named approver.",
    steps: [
      { id: "plan", title: "Plan the question", agent: "planner-agent", dependsOn: [] },
      { id: "retrieve", title: "Hybrid retrieval and rerank", agent: "retrieval-agent", dependsOn: ["plan"] },
      { id: "expand", title: "Call-graph expansion", agent: "tracer-agent", dependsOn: ["retrieve"], tools: ["find_symbol", "find_callers", "find_callees", "find_class_methods"] },
      { id: "verify", title: "Verify every citation", agent: "verifier-agent", dependsOn: ["expand"] },
      { id: "change-plan", title: "Draft the change plan", agent: "change-plan-agent", dependsOn: ["verify"] },
      { id: "approval", title: "Human approval gate", agent: "human-in-the-loop", dependsOn: ["change-plan"], gate: "human" },
    ],
  },
  {
    id: "table-lookup",
    name: "Structured table lookup",
    description: "Query the legacy rule and fee tables as structured tools, add the enforcement site, verify the cited rows, then answer.",
    steps: [
      { id: "plan", title: "Plan the question", agent: "planner-agent", dependsOn: [] },
      { id: "lookup", title: "Structured table lookups", agent: "tracer-agent", dependsOn: ["plan"], tools: ["lookup_procedure_rule", "lookup_fee", "find_callers"] },
      { id: "verify", title: "Verify every citation", agent: "verifier-agent", dependsOn: ["lookup"] },
      { id: "answer", title: "Answer from verified claims", agent: "narrator-agent", dependsOn: ["verify"] },
    ],
  },
];

export interface AuditEntry {
  n: number;
  action: string;
  who: string;
  hash: string;
}

export interface Approval {
  required: true;
  status: "pending" | "approved" | "rejected";
  plan: { step: number; action: string; citations: { file: string; line: number }[] }[];
  approver?: string;
  decidedAt?: string;
}

export interface RunCitation {
  file: string;
  line: number;
  code: string;
  claimId: string;
}

export interface RunResult {
  runId: string;
  question: string;
  pattern: PatternDef;
  plan: Plan;
  trace: TraceStep[];
  evidence: { file: string; symbol: string; startLine: number; endLine: number; score: number; matchedTerms: string[]; text: string }[];
  toolCalls: { tool: string; args: Record<string, unknown>; ok: boolean; summary: string }[];
  claims: Claim[];
  verified: Claim[];
  rejected: RejectedClaim[];
  answer: { text: string; status: "grounded" | "insufficient_evidence"; tier: string; label: string; modelUsed: boolean };
  approval: Approval | null;
  audit: AuditEntry[];
  citations: RunCitation[];
}

function chainHash(prev: string, entry: object): string {
  return createHash("sha256").update(prev + "|" + JSON.stringify(entry)).digest("hex");
}

export function appendAudit(run: RunResult, action: string, who: string): AuditEntry {
  const prev = run.audit.length === 0 ? "genesis" : run.audit[run.audit.length - 1].hash;
  const base = { n: run.audit.length + 1, action, who, runId: run.runId };
  const entry: AuditEntry = { n: base.n, action, who, hash: chainHash(prev, base) };
  run.audit.push(entry);
  return entry;
}

export class ApprovalError extends Error {}

export function decideApproval(run: RunResult, approver: string, decision: "approve" | "reject"): Approval {
  if (!run.approval) throw new ApprovalError("this run has no approval step");
  if (run.approval.status !== "pending") throw new ApprovalError(`this plan was already ${run.approval.status}`);
  const who = approver.trim();
  if (!who) throw new ApprovalError("an approver name is required");
  if (who.length > 80) throw new ApprovalError("approver name is too long");
  run.approval.status = decision === "approve" ? "approved" : "rejected";
  run.approval.approver = who;
  run.approval.decidedAt = new Date().toISOString();
  appendAudit(run, decision === "approve" ? "approve-change-plan" : "reject-change-plan", who);
  return run.approval;
}

export function templateAnswer(patternId: string, verified: Claim[]): string {
  if (verified.length === 0) {
    return "No verified evidence in the repository supports an answer to this question: retrieval and verification found no claim that could be traced to a matching source line.";
  }
  const shown = verified.slice(0, 6).map((c) => c.text).join(" ");
  if (patternId === "impact-analysis") {
    return `Draft change plan from ${verified.length} verified claims; nothing is released until a named approver approves it. ${shown}`;
  }
  return `Verified from the repository: ${shown}`;
}

export interface RunOptions {
  model?: CodeModel;
  visitor?: string;
  narrate?: boolean;
}

export async function runQuestion(question: string, opts: RunOptions = {}): Promise<RunResult> {
  const model = opts.model ?? buildModel();
  const plan = planQuestion(model, question);
  const pattern = PATTERNS.find((p) => p.id === plan.patternId)!;
  const runId = randomUUID().slice(0, 12);
  const trace: TraceStep[] = [];
  trace.push({
    id: "plan",
    title: pattern.steps[0].title,
    agent: "planner-agent",
    status: "done",
    detail: plan.reasoning,
    data: { pattern: plan.patternId, intent: plan.intent, keyTerms: plan.keyTerms, procedureCode: plan.procedureCode, targetSymbol: plan.targetSymbol },
  });

  let retrieval = null;
  if (pattern.steps.some((s) => s.id === "retrieve")) {
    const r = runRetrievalAgent(model, plan);
    retrieval = r.retrieval;
    trace.push({ ...r.trace, title: "Hybrid retrieval and rerank" });
  }

  const tracer = runTracerAgent(model, plan, retrieval);
  for (const t of tracer.trace) {
    const stepDef = pattern.steps.find((s) => s.id === t.id);
    trace.push({ ...t, title: stepDef?.title ?? t.title });
  }

  const verify = verifyClaims(model, tracer.claims);
  trace.push({
    id: "verify",
    title: "Verify every citation",
    agent: "verifier-agent",
    status: "done",
    detail:
      tracer.claims.length === 0
        ? "No candidate claims to verify."
        : `${verify.verified.length} claim(s) verified, ${verify.rejected.length} rejected; ${verify.citationsOk}/${verify.citationsTotal} citations point at a real line containing an anchor token.`,
    data: {
      verified: verify.verified.map((c) => c.id),
      rejected: verify.rejected.map((r) => ({ id: r.claim.id, text: r.claim.text, reasons: r.reasons })),
    },
  });

  let approval: Approval | null = null;
  if (plan.patternId === "impact-analysis") {
    if (verify.verified.length > 0) {
      const steps = verify.verified.map((c, i) => ({
        step: i + 1,
        action:
          c.kind === "definition"
            ? `Change the definition: ${c.text}`
            : c.kind === "usage"
              ? `Update the caller: ${c.text}`
              : `Re-check this path before release: ${c.text}`,
        citations: c.citations,
      }));
      approval = { required: true, status: "pending", plan: steps };
      trace.push({
        id: "change-plan",
        title: "Draft the change plan",
        agent: "change-plan-agent",
        status: "done",
        detail: `${steps.length} slice(s) drafted, each tied to verified evidence.`,
        data: { steps },
      });
      trace.push({
        id: "approval",
        title: "Human approval gate",
        agent: "human-in-the-loop",
        status: "done",
        detail: "Waiting for a named approver before the change plan is released.",
      });
    } else {
      trace.push({
        id: "change-plan",
        title: "Draft the change plan",
        agent: "change-plan-agent",
        status: "skipped",
        detail: "No verified evidence, so no change plan was drafted.",
      });
    }
  }

  const fallback = templateAnswer(plan.patternId, verify.verified);
  const status: "grounded" | "insufficient_evidence" = verify.verified.length > 0 ? "grounded" : "insufficient_evidence";
  let answerText = fallback;
  let tier = "offline";
  let label = "deterministic template";
  let modelUsed = false;
  const exactRows = plan.patternId === "table-lookup";
  if (verify.verified.length > 0 && opts.narrate !== false && !exactRows) {
    const reply = await narrate(question, verify.verified.map((c) => c.text), fallback, opts.visitor ?? "");
    answerText = reply.text;
    tier = reply.tier;
    label = reply.label;
    modelUsed = reply.modelUsed;
  }
  trace.push({
    id: "answer",
    title: "Answer from verified claims",
    agent: "narrator-agent",
    status: status === "grounded" ? "done" : "skipped",
    detail:
      status === "insufficient_evidence"
        ? "Declined to answer: zero claims survived verification."
        : modelUsed
          ? `Model narration accepted; every number in it appears in the verified claims (tier: ${tier}; ${label}).`
          : exactRows
            ? "Table rows are quoted verbatim by the template; a small model is not allowed to paraphrase a yes/no flag."
            : `Deterministic template shown (${label}).`,
  });

  const citations: RunCitation[] = [];
  for (const c of verify.verified) {
    for (const cite of c.citations) {
      const code = model.files.get(cite.file)?.[cite.line - 1]?.trim() ?? "";
      citations.push({ file: cite.file, line: cite.line, code, claimId: c.id });
    }
  }

  const run: RunResult = {
    runId,
    question,
    pattern,
    plan,
    trace,
    evidence: retrieval
      ? retrieval.hits.slice(0, 5).map((h) => ({
          file: h.chunk.file,
          symbol: h.chunk.symbol,
          startLine: h.chunk.startLine,
          endLine: h.chunk.endLine,
          score: h.score,
          matchedTerms: h.matchedTerms,
          text: h.chunk.text,
        }))
      : [],
    toolCalls: tracer.toolCalls,
    claims: tracer.claims,
    verified: verify.verified,
    rejected: verify.rejected,
    answer: { text: answerText, status, tier, label, modelUsed },
    approval,
    audit: [],
    citations,
  };
  appendAudit(run, "run", "visitor");
  return run;
}

import { Limiter, Run, StepEvent } from "./engine";
import { Ask, SYSTEM, factsPrompt, groundingProblem, templateComment } from "./llm";
import { runAgent } from "./rules";
import { Agent, Finding, Revision } from "./types";

export const AGENTS: Agent[] = ["zoning", "egress", "accessibility"];
export type Status = "INCOMPLETE" | "CORRECTIONS REQUIRED" | "HUMAN REVIEW" | "NO FINDINGS";

export interface ReviewResult {
  revision: string;
  status: Status;
  findings: Finding[];
  notReviewed: Agent[];
  events: StepEvent[];
}

export function statusOf(findings: Finding[], notReviewed: Agent[]): Status {
  if (notReviewed.length) return "INCOMPLETE";
  if (findings.some((f) => f.verdict === "violation")) return "CORRECTIONS REQUIRED";
  return findings.length ? "HUMAN REVIEW" : "NO FINDINGS";
}

const AGENT_OPTS = { retries: 2, backoffMs: 60 };
const COMMENT_OPTS = { retries: 1, backoffMs: 60 };
const limiter = new Limiter(3);

/** Fan out one step per specialist agent, merge, then word each finding. A failed agent makes the review INCOMPLETE; it is never read as "nothing found". */
export async function review(run: Run, rev: Revision): Promise<ReviewResult> {
  const agentRuns = await Promise.all(AGENTS.map((a) => run.step(`agent:${a}`, () => runAgent(a, rev), AGENT_OPTS)));
  const findings: Finding[] = [];
  const notReviewed: Agent[] = [];
  agentRuns.forEach((r, i) => (r.ok ? findings.push(...r.value) : notReviewed.push(AGENTS[i])));
  findings.sort((a, b) => (a.verdict === b.verdict ? a.id.localeCompare(b.id) : a.verdict === "violation" ? -1 : 1));

  findings.forEach((f) => (f.comment = { text: templateComment(f), source: "template", tier: "", note: "" }));

  return { revision: rev.id, status: statusOf(findings, notReviewed), findings, notReviewed, events: run.events };
}

export interface Diff { resolved: Finding[]; persisting: Finding[]; added: Finding[]; changed: { finding: Finding; was: string }[] }

export function diff(prev: ReviewResult, next: ReviewResult): Diff {
  const before = new Map(prev.findings.map((f) => [f.id, f]));
  const after = new Map(next.findings.map((f) => [f.id, f]));
  const d: Diff = { resolved: [], persisting: [], added: [], changed: [] };
  for (const f of prev.findings) if (!after.has(f.id)) d.resolved.push(f);
  for (const f of next.findings) {
    const was = before.get(f.id);
    if (!was) d.added.push(f);
    else if (was.verdict !== f.verdict) d.changed.push({ finding: f, was: was.verdict });
    else d.persisting.push(f);
  }
  return d;
}

/** One model call per finding, on demand. The sentence is kept only if it states both numbers and invents none; otherwise the template stays and the note says why. */
export async function wordFinding(run: Run, rev: Revision, f: Finding, ask: Ask): Promise<NonNullable<Finding["comment"]>> {
  const fallback = { text: templateComment(f), source: "template" as const, tier: "", note: "" };
  const r = await run.step(`comment:${rev.id}:${f.id}`, async () => {
    const a = await ask(SYSTEM, factsPrompt(f));
    return { text: a.text, tier: a.label || a.tier };
  }, COMMENT_OPTS, limiter);
  if (!r.ok) return { ...fallback, note: `model step failed after retries: ${r.error}` };
  const problem = groundingProblem(r.value.text, f);
  return problem ? { ...fallback, tier: r.value.tier, note: `model sentence rejected (${problem}): "${r.value.text.slice(0, 120)}"` } : { text: r.value.text, source: "model", tier: r.value.tier, note: "" };
}

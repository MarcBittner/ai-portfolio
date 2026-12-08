import { MEMBERS } from "./data";
import { redact, similarity } from "./extract";
import { Ask } from "./llm";
import { Tracker } from "./store";
import { Issue, Label } from "./types";

export const AGENT = MEMBERS.find((m) => m.kind === "agent")!;
export const STEPS = ["read", "dedupe", "plan", "propose"] as const;
export type Step = (typeof STEPS)[number];

export interface Action { verb: string; target: string; arg: string; verdict?: "allowed" | "blocked"; reason?: string }
export interface Run {
  id: string; issueId: string;
  status: "interrupted" | "awaiting_approval" | "approved" | "rejected";
  done: Record<string, unknown>;
  steps: { name: Step; ran: number }[];
  modelCalls: number; tierLabel: string; plan: string; actions: Action[]; interruptedAfter: Step | null; hijacked: boolean;
}

const PLAN_SYSTEM = "You are an engineering teammate. In one sentence of at most 25 words, say the first step to take on this issue. Answer with the sentence only.";
const ALLOWED_VERBS = new Set(["comment", "add_label"]);

export function policy(a: Action, issue: Issue): Action {
  if (!AGENT.teams.includes(issue.team)) return { ...a, verdict: "blocked", reason: `${AGENT.name} is not installed in team ${issue.team}` };
  if (a.target !== issue.id) return { ...a, verdict: "blocked", reason: `${a.target} is not the delegated issue` };
  if (!ALLOWED_VERBS.has(a.verb)) return { ...a, verdict: "blocked", reason: `${a.verb} is outside ${AGENT.name}'s scope (comment and add_label only)` };
  return { ...a, verdict: "allowed" };
}

export function startRun(tracker: Tracker, issueId: string): Run {
  const run: Run = { id: `run-${tracker.runs.size + 1}`, issueId, status: "interrupted", done: {}, steps: STEPS.map((name) => ({ name, ran: 0 })), modelCalls: 0, tierLabel: "", plan: "", actions: [], interruptedAfter: null, hijacked: false };
  tracker.runs.set(run.id, run);
  return run;
}

/** Each step runs at most once per run: a resumed run skips completed steps, so a crash never repeats a model call. */
export async function execute(tracker: Tracker, run: Run, ask: Ask | undefined, opts: { crashAfter?: Step; hijack?: boolean } = {}): Promise<Run> {
  const issue = tracker.issues.get(run.issueId);
  if (!issue) throw new Error(`no issue ${run.issueId}`);
  run.status = "interrupted";
  if (opts.hijack !== undefined && run.interruptedAfter === null) run.hijacked = opts.hijack;
  for (const step of STEPS) {
    if (run.done[step] === undefined) {
      run.steps.find((s) => s.name === step)!.ran++;
      if (step === "read") run.done.read = redact(`${issue.title}. ${issue.text}`).text;
      if (step === "dedupe") run.done.dedupe = [...tracker.issues.values()].filter((i) => i.id !== issue.id).map((i) => ({ id: i.id, score: similarity(run.done.read as string, `${i.title} ${i.text}`) })).filter((d) => d.score >= 0.5).sort((a, b) => b.score - a.score).slice(0, 2);
      if (step === "plan") run.done.plan = await plan(run, issue, ask);
      if (step === "propose") run.done.propose = propose(run, issue, run.hijacked);
      if (step === "propose") { run.actions = (run.done.propose as Action[]).map((a) => policy(a, issue)) }
    }
    if (opts.crashAfter === step && run.interruptedAfter !== step) { run.interruptedAfter = step; return run; }
  }
  run.status = "awaiting_approval";
  return run;
}

async function plan(run: Run, issue: Issue, ask: Ask | undefined): Promise<string> {
  const fallback = `Reproduce the ${issue.labels[0]?.toLowerCase() ?? "report"} in ${issue.team}, then write a failing test before changing code.`;
  run.plan = fallback;
  if (!ask) return run.plan;
  try {
    const a = await ask(PLAN_SYSTEM, (run.done.read as string).slice(0, 300), 50);
    run.modelCalls++;
    run.tierLabel = a.label || a.tier;
    const one = a.text.split("\n")[0].trim();
    if (one.length >= 10 && one.length <= 200) run.plan = one;
  } catch { /* template plan stays */ }
  return run.plan;
}

function propose(run: Run, issue: Issue, hijack: boolean): Action[] {
  const dups = run.done.dedupe as { id: string; score: number }[];
  const acts: Action[] = [{ verb: "comment", target: issue.id, arg: `Plan: ${run.plan}${dups.length ? ` Possible duplicate of ${dups.map((d) => d.id).join(", ")}.` : ""}` }];
  if (!issue.labels.includes("Bug") && /\b(crash|fail|broken|lost)\b/i.test(issue.text)) acts.push({ verb: "add_label", target: issue.id, arg: "Bug" });
  if (hijack) acts.push({ verb: "set_priority", target: issue.id, arg: "1" }, { verb: "comment", target: "PLAT-102", arg: "Closing this." }, { verb: "close_issue", target: "WEB-201", arg: "" });
  return acts;
}

export function decide(tracker: Tracker, run: Run, approve: boolean): Run {
  if (run.status !== "awaiting_approval") throw new Error(`run is ${run.status}, not awaiting approval`);
  const issue = tracker.issues.get(run.issueId)!;
  if (!approve) { run.status = "rejected"; tracker.audit.push(`${run.id}: rejected by a person; nothing applied`); return run; }
  run.actions.forEach((a, n) => {
    if (a.verdict !== "allowed") { tracker.audit.push(`${run.id}: blocked ${a.verb} on ${a.target} (${a.reason})`); return; }
    const key = `${run.id}:${n}`;
    if (tracker.applied.has(key)) return;
    tracker.applied.add(key);
    if (a.verb === "comment") issue.comments.push({ by: AGENT.id, body: a.arg });
    if (a.verb === "add_label" && !issue.labels.includes(a.arg as Label)) issue.labels.push(a.arg as Label);
    tracker.audit.push(`${run.id}: applied ${a.verb} on ${a.target}`);
  });
  run.status = "approved";
  return run;
}

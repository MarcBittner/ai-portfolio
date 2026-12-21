import * as llm from "./llm";
import { handleRpc } from "./mcp";
import { byId } from "./spec";

export interface Step {
  tool: string;
  args: object;
  summary: string;
}

export interface AgentRun {
  steps: Step[];
  outcomeBefore: string;
  outcomeAfter: string | null;
  note: string;
  noteSource: string;
  noteLabel: string;
}

let nextId = 1;
function call(name: string, args: Record<string, unknown>): any {
  const res: any = handleRpc({ jsonrpc: "2.0", id: nextId++, method: "tools/call", params: { name, arguments: args } });
  if (res.result?.isError) throw new Error(res.result.content[0].text);
  return res.result.structuredContent;
}

const NOTE_SYSTEM = "You write merge request notes for a shared Terraform module. Reply with two short plain sentences using only the facts given. Name the version bump.";

export function codeNote(change: string, before: string, after: string | null, edits: string[], bump: string): string {
  if (before === "ready") return `${change} passes every job and needs a ${bump} release. A person still presses play on the release job.`;
  const fix = edits.length ? `The drafted fix: ${edits.join("; ")}.` : "No automatic fix exists.";
  return `${change} was blocked by the pipeline. ${fix} After the fix the pipeline is ${after ?? "not re-run"} and the release is ${bump}.`;
}

export function noteAccepted(text: string, after: string | null, bump: string): boolean {
  const t = text.toLowerCase();
  if (t.length < 20 || !t.includes(bump)) return false;
  if (after !== "ready" && /safe to merge|approved|all checks pass|ready to merge/.test(t)) return false;
  return true;
}

export async function runAgent(changeId: string, visitor = ""): Promise<AgentRun> {
  const change = byId(changeId);
  if (!change) throw new Error(`unknown change ${changeId}`);
  const steps: Step[] = [];
  const log = (tool: string, args: object, out: any, summary: string) => { steps.push({ tool, args, summary }); return out; };

  const tools = handleRpc({ jsonrpc: "2.0", id: nextId++, method: "tools/list" }) as any;
  steps.push({ tool: "tools/list", args: {}, summary: `${tools.result.tools.length} tools offered` });
  const policy = log("check_policy", { change_id: changeId }, call("check_policy", { change_id: changeId }), "");
  steps[steps.length - 1].summary = policy.findings.length ? policy.findings.map((f: any) => f.rule).join(", ") : "no findings";
  const pipe = call("run_pipeline", { change_id: changeId });
  steps.push({ tool: "run_pipeline", args: { change_id: changeId }, summary: `${pipe.status}: ${pipe.stages.map((s: any) => `${s.job} ${s.status}`).join(", ")}` });

  let edits: string[] = [];
  let after: string | null = null;
  let fixed = false;
  if (pipe.status === "failed") {
    const fix = call("draft_fix", { change_id: changeId });
    edits = fix.edits;
    steps.push({ tool: "draft_fix", args: { change_id: changeId }, summary: edits.length ? edits.join("; ") : "nothing to change" });
    const again = call("run_pipeline", { change_id: changeId, fixed: true });
    after = again.status;
    fixed = true;
    steps.push({ tool: "run_pipeline", args: { change_id: changeId, fixed: true }, summary: `after the fix: ${again.status}` });
  }
  const plan = call("plan_release", { change_id: changeId, fixed });
  steps.push({ tool: "plan_release", args: { change_id: changeId, fixed }, summary: `needs ${plan.required}, declared ${plan.declared}, tag ${plan.tag ?? "none"}` });

  const bump = plan.required === "none" ? "patch" : plan.required;
  const facts = `Change: ${change.title}. Pipeline before: ${pipe.status}. After the fix: ${after ?? "not needed"}. Fix edits: ${edits.join("; ") || "none"}. Version bump: ${bump}.`;
  const fallback = codeNote(change.title, pipe.status, after, edits, bump);
  if (!llm.configured()) return { steps, outcomeBefore: pipe.status, outcomeAfter: after, note: fallback, noteSource: "code-written", noteLabel: "no model gateway configured" };
  try {
    const a = await llm.chat(NOTE_SYSTEM, facts, visitor, 60);
    if (!noteAccepted(a.text, after ?? pipe.status, bump)) return { steps, outcomeBefore: pipe.status, outcomeAfter: after, note: fallback, noteSource: "code-written", noteLabel: `model note rejected by the checks (tier ${a.tier})` };
    return { steps, outcomeBefore: pipe.status, outcomeAfter: after, note: a.text.trim(), noteSource: "model", noteLabel: `${a.label} (tier ${a.tier})` };
  } catch (e) {
    return { steps, outcomeBefore: pipe.status, outcomeAfter: after, note: fallback, noteSource: "code-written", noteLabel: `model unavailable: ${(e as Error).message}` };
  }
}

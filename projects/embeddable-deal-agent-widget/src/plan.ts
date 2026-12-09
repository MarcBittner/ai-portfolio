import { z } from "zod";
import { TOOL_NAMES, type ToolName } from "./tools.ts";

export function rulePlan(message: string): ToolName[] {
  const m = message.toLowerCase();
  if (/opportunit|which accounts|who should|pipeline|at risk/.test(m)) return ["find_opportunities"];
  if (/follow.?up|email|reach out|send/.test(m)) return ["lookup_account", "build_business_case", "draft_followup"];
  if (/business case|roi|expan|worth|justify/.test(m)) return ["lookup_account", "build_business_case", "search_playbook"];
  if (/tell me about|status|usage|renew|look up/.test(m)) return ["lookup_account"];
  return ["search_playbook"];
}

// The model sees only the user's words and the tool list, never CRM text, so a note stored in a record cannot add a tool call.
export const PLANNER_SYSTEM = `You route a sales question to tools. Reply with JSON only: {"tools":["name"]}.
find_opportunities = rank all accounts.
lookup_account = facts about one account.
build_business_case = ROI or expansion numbers for one account.
draft_followup = write or send an email to one account.
search_playbook = how to handle an objection or policy question.`;

const Plan = z.object({ tools: z.array(z.enum(TOOL_NAMES)).min(1).max(4) });

export function parsePlan(reply: string): ToolName[] | null {
  const json = reply.match(/\{[\s\S]*\}/)?.[0];
  if (!json) return null;
  try {
    const parsed = Plan.safeParse(JSON.parse(json));
    return parsed.success ? [...new Set(parsed.data.tools)] : null;
  } catch {
    return null;
  }
}

// A side effect needs the user to have asked for one, whatever the model proposed.
export function guardPlan(message: string, plan: ToolName[]) {
  const asked = /follow.?up|e-?mail|reach out|send|draft|write/i.test(message);
  const blocked = plan.filter((t) => t === "draft_followup" && !asked);
  const tools = plan.filter((t) => !blocked.includes(t));
  if (tools.includes("draft_followup") && !tools.includes("build_business_case")) tools.splice(tools.indexOf("draft_followup"), 0, "build_business_case");
  // A business case is never shown without the playbook rule that applies to it.
  if (tools.includes("build_business_case") && !tools.includes("draft_followup") && !tools.includes("search_playbook")) tools.push("search_playbook");
  return { tools, blocked };
}

export function unverifiedNumbers(answer: string, evidence: string): string[] {
  const norm = (s: string) => (s.match(/\d[\d,]*(\.\d+)?/g) ?? []).map((n) => String(Number(n.replace(/,/g, ""))));
  const known = new Set(norm(evidence));
  return norm(answer).filter((n) => !known.has(n));
}

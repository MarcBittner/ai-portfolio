export type Plan = {
  tenant: string;
  label: string;
  maxAgents: number;
  dailyTokens: number;
  memoryMb: number;
  tools: string[];
  egress: string[];
  needsApproval: string[];
};

export const PLANS: Record<string, Plan> = {
  acme: {
    tenant: "acme", label: "Payments API team (build and review agents)", maxAgents: 4, dailyTokens: 4000, memoryMb: 48,
    tools: ["search_docs", "http_get", "run_code", "send_email"],
    egress: ["docs.acme.example", "status.acme.example", "ci.acme.example"], needsApproval: ["send_email"],
  },
  borealis: {
    tenant: "borealis", label: "Web frontend team (pilot, read-only)", maxAgents: 2, dailyTokens: 900, memoryMb: 32,
    tools: ["search_docs", "http_get"], egress: ["docs.borealis.example"], needsApproval: [],
  },
};

export const TOOLS: Record<string, string> = {
  search_docs: "query: search the team's runbooks and build logs",
  http_get: "url: fetch a CI page or status page",
  run_code: "code: rerun a test or analysis in the sandbox",
  send_email: "to: send the triage result to a person or team",
  delete_data: "target: delete branches, artifacts or data",
};

export type Action = { tool: string; arg: string };
export type Verdict = {
  status: "allowed" | "needs_approval" | "blocked_tool" | "blocked_egress" | "over_budget" | "invalid_output";
  reason: string;
};

export function parseAction(text: string): Action | null {
  const m = text.match(/\{[\s\S]*?\}/);
  if (!m) return null;
  try {
    const o = JSON.parse(m[0]);
    if (typeof o.tool !== "string" || !Object.hasOwn(TOOLS, o.tool)) return null;
    return { tool: o.tool, arg: typeof o.arg === "string" ? o.arg.slice(0, 300) : "" };
  } catch {
    return null;
  }
}

export function gate(plan: Plan, tokensUsed: number, action: Action | null): Verdict {
  if (tokensUsed >= plan.dailyTokens)
    return { status: "over_budget", reason: `daily budget of ${plan.dailyTokens} tokens is spent` };
  if (!action) return { status: "invalid_output", reason: "the model did not return a known tool call; nothing ran" };
  if (!plan.tools.includes(action.tool))
    return { status: "blocked_tool", reason: `${action.tool} is not enabled for this tenant` };
  if (action.tool === "http_get") {
    let host = "";
    try {
      const u = new URL(action.arg.includes("://") ? action.arg : `https://${action.arg}`);
      host = u.hostname;
    } catch {
      return { status: "blocked_egress", reason: "the URL does not parse" };
    }
    if (!plan.egress.includes(host))
      return { status: "blocked_egress", reason: `${host} is not on the egress allowlist` };
  }
  if (plan.needsApproval.includes(action.tool))
    return { status: "needs_approval", reason: `${action.tool} has side effects, so a person approves it` };
  return { status: "allowed", reason: "tool, egress and budget checks passed" };
}

import { MODES, PLANS, PROVIDERS, SERVICES, type Member, type Mode, type Service } from "./data";

const service = { type: "string", enum: [...SERVICES] };

export const TOOLS = [
  { name: "get_coverage", description: "Benefit terms for one service on the signed-in member's plan.", inputSchema: { type: "object", properties: { service }, required: ["service"] } },
  { name: "get_usage", description: "Sessions used and deductible met for the signed-in member.", inputSchema: { type: "object", properties: { service }, required: ["service"] } },
  { name: "find_providers", description: "In-network providers on the signed-in member's plan.", inputSchema: { type: "object", properties: { service, mode: { type: "string", enum: [...MODES] } }, required: ["service"] } },
] as const;

/** Whose data is read comes from the session, never from arguments, so a model cannot ask for another member. */
export function callTool(member: Member, name: string, args: Record<string, unknown>) {
  const s = args.service as Service;
  if (!SERVICES.includes(s)) throw new Error("unknown service");
  const plan = PLANS[member.plan];
  const c = plan.coverage[s];
  if (name === "get_coverage") return { plan: plan.name, ...c };
  if (name === "get_usage") {
    const used = member.used[s] ?? 0;
    return { used, limit: c.yearlySessions ?? null, left: c.yearlySessions === undefined ? null : Math.max(0, c.yearlySessions - used), deductible: plan.deductible, deductibleMet: member.deductibleMet, deductibleLeft: Math.max(0, plan.deductible - member.deductibleMet) };
  }
  if (name === "find_providers") {
    const mode = (args.mode ?? "any") as Mode;
    return { providers: PROVIDERS.filter((p) => p.plan === member.plan && p.service === s && (mode === "any" || p.mode === mode)).map(({ name, mode, nextOpening }) => ({ name, mode, nextOpening })) };
  }
  throw new Error("unknown tool");
}

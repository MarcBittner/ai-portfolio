import { ACTIONS, check, evidenceFor, gate, parseProposal } from "./agent.js";
import type { Fixes } from "./evv.js";

const visitArg = { type: "object", properties: { visit_id: { type: "string" } }, required: ["visit_id"] };
export const TOOLS = [
  { name: "list_held_visits", description: "Visits that cannot be billed yet, with the rule that holds each.", inputSchema: { type: "object", properties: {} } },
  { name: "read_records", description: "Schedule, attestation, service plan and authorization records for one visit.", inputSchema: visitArg },
  {
    name: "check_proposal", description: `Run the gate on a proposed fix. Actions: ${ACTIONS.join(", ")}. Nothing is changed.`,
    inputSchema: { type: "object", properties: { visit_id: { type: "string" }, action: { type: "string" }, value: { type: "string" }, evidence: { type: "array", items: { type: "string" } }, message: { type: "string" } }, required: ["visit_id", "action", "evidence"] },
  },
];

export function mcp(body: unknown, fixes: Record<string, Fixes>): object {
  const { id = null, method, params = {} } = (body ?? {}) as { id?: unknown; method?: string; params?: { name?: string; arguments?: Record<string, unknown> } };
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === "initialize") return ok({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "visit-to-claim-desk", version: "1.0.0" } });
  if (method === "tools/list") return ok({ tools: TOOLS });
  if (method !== "tools/call") return fail(-32601, "unknown method");
  const args = params.arguments ?? {};
  const visitId = String(args.visit_id ?? "");
  const known = check(fixes).some((c) => c.visit.id === visitId);
  const text = (value: unknown) => ok({ content: [{ type: "text", text: JSON.stringify(value) }] });
  if (params.name === "list_held_visits")
    return text(check(fixes).filter((c) => c.issues.length).map((c) => ({ visit_id: c.visit.id, problems: c.issues.map((i) => i.text) })));
  if (!known) return fail(-32602, "unknown visit_id");
  if (params.name === "read_records") return text(evidenceFor(visitId));
  if (params.name === "check_proposal") {
    const p = parseProposal(visitId, JSON.stringify(args));
    return p ? text(gate(p, fixes)) : fail(-32602, "action must be one of the allowed actions and evidence a list");
  }
  return fail(-32602, "unknown tool");
}

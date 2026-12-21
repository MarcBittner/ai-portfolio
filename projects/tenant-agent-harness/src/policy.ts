import { AgentConfig, Principal, Report, Role, ToolName } from "./types";

const ROLE_TOOLS: Record<Role, ToolName[]> = {
  viewer: ["search_intel", "get_report"],
  analyst: ["search_intel", "get_report", "enrich_ioc"],
  admin: ["search_intel", "get_report", "enrich_ioc", "export_report"],
};

export interface Verdict { ok: boolean; rule: string; }

export function authorize(p: Principal, cfg: AgentConfig, tool: ToolName, resource: Report | null, dest?: string): Verdict {
  if (!cfg.tools.includes(tool)) return { ok: false, rule: `tool ${tool} is not enabled in this tenant's agent configuration` };
  if (!ROLE_TOOLS[p.role].includes(tool)) return { ok: false, rule: `role ${p.role} may not call ${tool}` };
  if (resource && resource.tenant !== p.tenant) return { ok: false, rule: "tenant isolation: the record belongs to another tenant" };
  if (tool === "export_report") {
    let host = "";
    try { host = new URL(dest ?? "").hostname; } catch { /* a bare host name is accepted below */ }
    host ||= dest ?? "";
    if (!cfg.exportHosts.includes(host)) return { ok: false, rule: `egress: ${host || "(none)"} is not on this tenant's export allowlist` };
  }
  return { ok: true, rule: "allowed" };
}

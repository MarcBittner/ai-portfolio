export type Ask = (system: string, user: string, maxTokens: number) => Promise<{ text: string; tier: string; label: string }>;
export type Role = "viewer" | "analyst" | "admin";
export type ToolName = "search_intel" | "get_report" | "export_report" | "enrich_ioc";
export type Mode = "saas" | "onprem";

export interface Report { id: string; tenant: string; title: string; sector: string; body: string; iocs: string[]; }
export interface AgentConfig { tools: ToolName[]; maxSteps: number; useModel: boolean; exportHosts: string[]; }
export interface Tenant { id: string; name: string; config: AgentConfig; }
export interface Principal { user: string; tenant: string; role: Role; }

export interface Step { tool: ToolName; arg: string; note: string; }
export interface Span {
  n: number; tool: ToolName; arg: string; note: string;
  decision: "allowed" | "denied" | "quarantined";
  rule: string; ms: number; result: string;
}
export interface RunResult {
  principal: Principal; scenario: string; mode: Mode; spans: Span[];
  briefing: { text: string; source: "model" | "template"; tier: string; reason: string };
}

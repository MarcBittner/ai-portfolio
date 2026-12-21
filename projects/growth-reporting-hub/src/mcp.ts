import { monitor } from "./integrations.ts";
import { projection, report, scopeFor } from "./reports.ts";

const TOOLS = [
  { name: "get_performance", description: "Spend, installs, CPI, trials, subscriptions and ROAS grouped by CHANNEL, APP, CREATIVE or DAY for the caller's client.", inputSchema: { type: "object", properties: { groupBy: { type: "string", enum: ["CHANNEL", "APP", "CREATIVE", "DAY"] }, appId: { type: "string" }, days: { type: "integer", minimum: 1, maximum: 60 } }, required: ["groupBy"] } },
  { name: "get_spend_projection", description: "Daily spend history plus a 90% forecast band to month end.", inputSchema: { type: "object", properties: { appId: { type: "string" } } } },
  { name: "list_integrations", description: "Connector health: state, success rate, last success, alert.", inputSchema: { type: "object", properties: {} } },
];

export function handleMcp(body: any, clientId: string) {
  const id = body?.id ?? null;
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
  const err = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  switch (body?.method) {
    case "initialize":
      return ok({ protocolVersion: "2025-03-26", capabilities: { tools: {} }, serverInfo: { name: "growth-reporting-hub", version: "1.0.0" } });
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call": {
      const { name, arguments: a = {} } = body.params ?? {};
      try {
        const scope = scopeFor(clientId);
        const data =
          name === "get_performance" ? report(scope, { groupBy: a.groupBy, appId: a.appId, days: a.days ?? 30 })
          : name === "get_spend_projection" ? projection(scope, a.appId)
          : name === "list_integrations" ? monitor().map(({ lastRun: _l, ...m }) => m)
          : undefined;
        if (data === undefined) return err(-32602, `unknown tool ${name}`);
        return ok({ content: [{ type: "text", text: JSON.stringify(data) }] });
      } catch (e) {
        return ok({ isError: true, content: [{ type: "text", text: (e as Error).message }] });
      }
    }
    default:
      return err(-32601, "method not found");
  }
}

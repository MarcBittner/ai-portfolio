import type { Engine } from "./engine.ts";

const TOOLS = [
  { name: "list_filings", description: "List filings, optionally by status (queued, working, filed, dead).", inputSchema: { type: "object", properties: { status: { type: "string" } } } },
  { name: "get_filing", description: "Get one filing by id.", inputSchema: { type: "object", properties: { id: { type: "integer" } }, required: ["id"] } },
];

// Read-only on purpose: changes go through the approval step, not through an agent's tool call.
export async function handleMcp(engine: Engine, msg: any): Promise<object | null> {
  const reply = (result: object) => ({ jsonrpc: "2.0", id: msg.id, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg?.id ?? null, error: { code, message } });
  if (msg?.jsonrpc !== "2.0" || typeof msg.method !== "string") return fail(-32600, "invalid request");
  if (msg.id === undefined) return null;
  switch (msg.method) {
    case "initialize":
      return reply({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "filing-queue", version: "1.0.0" } });
    case "ping":
      return reply({});
    case "tools/list":
      return reply({ tools: TOOLS });
    case "tools/call": {
      const { name, arguments: args = {} } = msg.params ?? {};
      const all = await engine.filings();
      let data: unknown;
      if (name === "list_filings") data = args.status ? all.filter((f) => f.status === args.status) : all;
      else if (name === "get_filing") data = all.find((f) => f.id === args.id) ?? null;
      else return fail(-32602, "unknown tool");
      return reply({ content: [{ type: "text", text: JSON.stringify(data) }] });
    }
    default:
      return fail(-32601, "method not found");
  }
}

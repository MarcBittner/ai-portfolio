import type { Member } from "./data";
import { TOOLS, callTool } from "./tools";

/** The coach's own tools, served over MCP (JSON-RPC) so a coding agent or another client gets the same scoped access. */
export function mcp(member: Member, req: Record<string, unknown>) {
  const reply = (body: object) => ({ jsonrpc: "2.0", id: req.id ?? null, ...body });
  const params = (req.params ?? {}) as { name?: string; arguments?: Record<string, unknown> };
  if (req.method === "initialize") return reply({ result: { protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "benefits-coach", version: "1.0.0" } } });
  if (req.method === "tools/list") return reply({ result: { tools: TOOLS } });
  if (req.method === "tools/call") {
    try {
      return reply({ result: { content: [{ type: "text", text: JSON.stringify(callTool(member, params.name ?? "", params.arguments ?? {})) }] } });
    } catch (e) {
      return reply({ result: { isError: true, content: [{ type: "text", text: (e as Error).message }] } });
    }
  }
  return reply({ error: { code: -32601, message: "method not found" } });
}

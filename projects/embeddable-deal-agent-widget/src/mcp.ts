import { z } from "zod";
import type { Db } from "./db.ts";
import { runTool, TOOL_NAMES, TOOLS, type ToolName } from "./tools.ts";

const exposed = TOOL_NAMES.filter((n) => !TOOLS[n].sideEffect);

// Minimal MCP over streamable HTTP (JSON responses only); read-only tools.
export async function mcp(db: Db, tenant: string, msg: { id?: unknown; method?: string; params?: any }) {
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id: msg.id, result });
  switch (msg.method) {
    case "initialize":
      return ok({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "deal-agent", version: "1.0.0" } });
    case "tools/list":
      return ok({ tools: exposed.map((name) => ({ name, description: TOOLS[name].description, inputSchema: z.toJSONSchema(TOOLS[name].input) })) });
    case "tools/call": {
      const name = msg.params?.name as ToolName;
      if (!exposed.includes(name)) return { jsonrpc: "2.0", id: msg.id, error: { code: -32602, message: "unknown or not exposed tool" } };
      try {
        return ok({ content: [{ type: "text", text: JSON.stringify(await runTool(db, tenant, name, msg.params?.arguments ?? {})) }] });
      } catch (e) {
        return ok({ isError: true, content: [{ type: "text", text: (e as Error).message }] });
      }
    }
    default:
      return { jsonrpc: "2.0", id: msg.id ?? null, error: { code: -32601, message: "method not found" } };
  }
}

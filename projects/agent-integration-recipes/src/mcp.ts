/** One MCP server per request, bound to a workspace's connections. The agent never sees a token. */
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { call, Step } from "./connection.js";
import { Provider, ProviderWorld } from "./providers.js";

export interface ToolSpec {
  provider: Provider; op: string; description: string; input: Record<string, z.ZodString>;
}

export const TOOLS: Record<string, ToolSpec> = {
  list_issues: { provider: "tracker", op: "list", description: "List issues, optionally by label", input: { label: z.string().max(40) } },
  get_ticket: { provider: "helpdesk", op: "get", description: "Read one support ticket", input: { id: z.string().max(20) } },
  get_account: { provider: "crm", op: "get", description: "Read one customer account", input: { name: z.string().max(80) } },
  add_account_note: { provider: "crm", op: "note", description: "Add a note to a customer account", input: { name: z.string().max(80), note: z.string().max(500) } },
  post_message: { provider: "chat", op: "post", description: "Post a message to a chat channel", input: { channel: z.string().max(40), text: z.string().max(1000) } },
};

export function mcpServer(world: ProviderWorld, log: (s: Step) => void): McpServer {
  const server = new McpServer({ name: "agent-integration-recipes", version: "0.1.0" });
  for (const [name, t] of Object.entries(TOOLS)) {
    server.registerTool(name, { description: t.description, inputSchema: t.input }, async (args: Record<string, string>) => {
      try {
        const result = await call(world, t.provider, t.op, args, log);
        return { content: [{ type: "text" as const, text: JSON.stringify(result) }] };
      } catch (e) {
        return { isError: true, content: [{ type: "text" as const, text: e instanceof Error ? e.message : String(e) }] };
      }
    });
  }
  return server;
}

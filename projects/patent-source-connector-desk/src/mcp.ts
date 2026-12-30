import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { Fault } from "./register.js";
import { SKILL, Stage, TOOLS } from "./tools.js";

export function mcpServer(stage: Stage, fault: Fault = "none"): McpServer {
  const server = new McpServer({ name: "patent-source-connector-desk", version: "1.0.0" });
  for (const [name, t] of Object.entries(TOOLS)) {
    if (t.from > stage) continue;
    server.registerTool(name, { description: t.description, inputSchema: { [t.arg]: z.string().max(200) } }, async (args: Record<string, string>) => {
      try {
        return { content: [{ type: "text" as const, text: JSON.stringify(t.run(args[t.arg], fault)) }] };
      } catch (e) {
        return { isError: true, content: [{ type: "text" as const, text: (e as Error).message }] };
      }
    });
  }
  server.registerPrompt("patent_answer_skill", { description: "The answering rules an agent should follow with these tools." }, () => ({
    messages: [{ role: "user" as const, content: { type: "text" as const, text: SKILL } }],
  }));
  return server;
}

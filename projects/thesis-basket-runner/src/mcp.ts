import type { Llm } from "./llm.ts";
import { createTake, view, type Take } from "./takes.ts";

// No approve or order tool on purpose: an outside agent can propose and read, only a person can spend.
const TOOLS = [
  { name: "propose_take", description: "Turn a plain-English belief into a weighted basket. Places no orders.",
    inputSchema: { type: "object", properties: { take: { type: "string" } }, required: ["take"] } },
  { name: "get_take", description: "Read a take: basket, account, orders and checks.",
    inputSchema: { type: "object", properties: { id: { type: "string" } }, required: ["id"] } },
];

export async function mcp(msg: any, takes: Map<string, Take>, llm: Llm | null, visitor: string) {
  const reply = (result: unknown) => ({ jsonrpc: "2.0", id: msg.id ?? null, result });
  const error = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg.id ?? null, error: { code, message } });
  const text = (v: unknown, isError = false) => reply({ content: [{ type: "text", text: JSON.stringify(v) }], isError });
  switch (msg.method) {
    case "initialize":
      return reply({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "thesis-basket-runner", version: "1.0.0" } });
    case "tools/list":
      return reply({ tools: TOOLS });
    case "tools/call": {
      const { name, arguments: args = {} } = msg.params ?? {};
      if (name === "propose_take") {
        try {
          const t = await createTake(String(args.take ?? ""), llm, visitor);
          takes.set(t.id, t);
          return text(view(t));
        } catch (e) {
          return text({ error: (e as Error).message }, true);
        }
      }
      if (name === "get_take") {
        const t = takes.get(String(args.id));
        return t ? text(view(t)) : text({ error: "no such take" }, true);
      }
      return error(-32602, `unknown tool ${name}`);
    }
    default:
      return error(-32601, "method not found");
  }
}

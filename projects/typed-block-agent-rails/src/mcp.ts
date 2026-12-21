import { BLOCK_TYPES } from "./blocks.js";
import { review, starter, type Scope } from "./rails.js";
import type { Space } from "./blocks.js";

const TOOLS = [
  { name: "list_blocks", description: "Block types a space can hold.", inputSchema: { type: "object", properties: {} } },
  { name: "get_space", description: "The current space and its blocks.", inputSchema: { type: "object", properties: {} } },
  {
    name: "propose_change",
    description: "Check a list of add/update/remove operations against the rails. Returns the diff or the reasons for refusal.",
    inputSchema: { type: "object", properties: { ops: { type: "array" }, allowedTypes: { type: "array", items: { type: "string" } } }, required: ["ops"] },
  },
];

type Rpc = { jsonrpc?: string; id?: string | number | null; method?: string; params?: Record<string, unknown> };
const text = (v: unknown, isError = false) => ({ content: [{ type: "text", text: JSON.stringify(v, null, 2) }], isError });

export function handleRpc(msg: Rpc, space: Space = starter()) {
  const reply = (result: unknown) => ({ jsonrpc: "2.0", id: msg.id ?? null, result });
  const error = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg.id ?? null, error: { code, message } });
  if (msg.jsonrpc !== "2.0" || typeof msg.method !== "string") return error(-32600, "invalid request");
  switch (msg.method) {
    case "initialize":
      return reply({ protocolVersion: "2025-03-26", capabilities: { tools: {} }, serverInfo: { name: "typed-block-agent-rails", version: "0.1.0" } });
    case "tools/list":
      return reply({ tools: TOOLS });
    case "tools/call": {
      const name = msg.params?.name;
      const args = (msg.params?.arguments ?? {}) as Record<string, unknown>;
      if (name === "list_blocks") return reply(text(BLOCK_TYPES));
      if (name === "get_space") return reply(text(space));
      if (name === "propose_change") {
        const allowed = Array.isArray(args.allowedTypes) ? args.allowedTypes.map(String) : BLOCK_TYPES;
        const scope = { allowedTypes: allowed.filter((t) => (BLOCK_TYPES as string[]).includes(t)), maxOps: 5 } as Scope;
        const v = review(space, scope, args.ops);
        return reply(text(v, !v.accepted));
      }
      return error(-32602, `unknown tool ${String(name)}`);
    }
    default:
      return error(-32601, `method not found: ${msg.method}`);
  }
}

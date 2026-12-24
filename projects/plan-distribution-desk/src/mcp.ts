import type { Store, Who } from "./store.js";

const TOOLS = [
  { name: "search_plan_document", description: "Find plan sections that match a question.", inputSchema: { type: "object", properties: { query: { type: "string" } }, required: ["query"] } },
  { name: "list_requests", description: "Requests in the queue with route and status. No names or message text.", inputSchema: { type: "object", properties: {} } },
];

type Rpc = { jsonrpc?: string; id?: number | string | null; method?: string; params?: { name?: string; arguments?: Record<string, unknown>; protocolVersion?: string } };

/** Read-only tools over JSON-RPC. There is no tool that writes or approves. */
export async function mcp(store: Store, who: Who, rpc: Rpc): Promise<object | null> {
  const ok = (result: object) => ({ jsonrpc: "2.0", id: rpc.id ?? null, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id: rpc.id ?? null, error: { code, message } });
  if (rpc.method?.startsWith("notifications/")) return null;
  if (rpc.method === "initialize") return ok({ protocolVersion: rpc.params?.protocolVersion ?? "2025-03-26", capabilities: { tools: {} }, serverInfo: { name: "plan-distribution-desk", version: "0.1.0" } });
  if (rpc.method === "tools/list") return ok({ tools: TOOLS });
  if (rpc.method !== "tools/call") return fail(-32601, "Method not found");
  const text = (v: unknown) => ok({ content: [{ type: "text", text: JSON.stringify(v) }] });
  if (rpc.params?.name === "search_plan_document") {
    const query = rpc.params.arguments?.query;
    if (typeof query !== "string" || !query.trim()) return fail(-32602, "query is required");
    return text((await store.search(query)).map(({ id, title, body }) => ({ section: id, title, body })));
  }
  if (rpc.params?.name === "list_requests") {
    return text((await store.requests(who)).map((r) => ({ id: r.id, type: r.result.fields.type, route: r.route, status: r.status })));
  }
  return fail(-32602, "Unknown tool");
}

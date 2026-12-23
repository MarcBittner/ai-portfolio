import { cashflows, funds } from "./api.js";
import { audit, scoped, type Ctx } from "./db.js";

export const TOOLS = [
  { name: "fund_performance", description: "Paid-in, distributed, NAV, DPI and TVPI for each of the client's funds.", inputSchema: { type: "object", properties: {}, additionalProperties: false } },
  { name: "fund_cashflows", description: "Cashflows of one fund. Investors appear by reference only.", inputSchema: { type: "object", properties: { fund_id: { type: "string" } }, required: ["fund_id"], additionalProperties: false } },
  { name: "investor_names", description: "Investor names. Blocked for agents by a database column grant.", inputSchema: { type: "object", properties: {}, additionalProperties: false } },
];

type Call = { jsonrpc?: string; id?: number | string | null; method?: string; params?: { name?: string; arguments?: Record<string, unknown>; protocolVersion?: string } };

async function tool(client: string, name: string, args: Record<string, unknown>): Promise<unknown> {
  const ctx: Ctx = { client, role: "agent" };
  return scoped(ctx, async (c) => {
    let out: unknown[];
    if (name === "fund_performance") out = (await funds(c, ctx)).map(({ cashflows: _, ...f }) => f);
    else if (name === "fund_cashflows") out = await cashflows(c, ctx, String(args.fund_id ?? ""));
    else if (name === "investor_names") out = (await c.query("SELECT ref, name FROM investors ORDER BY ref")).rows;
    else throw new Error(`Unknown tool ${name}`);
    await audit(c, ctx, `tool ${name}`, out.length);
    return out;
  });
}

/** Stateless JSON-RPC handling of the MCP methods an agent needs to find and call tools. */
export async function rpc(client: string, msg: Call): Promise<object | null> {
  const reply = (result: object) => ({ jsonrpc: "2.0", id: msg.id ?? null, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg.id ?? null, error: { code, message } });
  if (msg.method?.startsWith("notifications/")) return null;
  if (msg.method === "initialize")
    return reply({ protocolVersion: msg.params?.protocolVersion ?? "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "fund-data-intake-desk", version: "1.0.0" } });
  if (msg.method === "ping") return reply({});
  if (msg.method === "tools/list") return reply({ tools: TOOLS });
  if (msg.method !== "tools/call") return fail(-32601, "Method not found");
  const name = String(msg.params?.name ?? "");
  try {
    return reply({ content: [{ type: "text", text: JSON.stringify(await tool(client, name, msg.params?.arguments ?? {})) }], isError: false });
  } catch (e) {
    const denied = (e as { code?: string }).code === "42501";
    const text = denied ? `Refused by the database: ${(e as Error).message}` : (e as Error).message;
    await scoped({ client, role: "agent" }, (c) => audit(c, { client, role: "agent" }, `tool ${name}: ${denied ? "refused" : "failed"}`, 0));
    return reply({ content: [{ type: "text", text }], isError: true });
  }
}

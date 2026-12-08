import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { Scope, verify } from "./core/auth";
import { coreLookup, parseRecord } from "./core/legacy";

const memberId = z.string().regex(/^[A-Z]{2}\d{6}$/);
const reply = (data: unknown, isError = false) => ({ content: [{ type: "text" as const, text: JSON.stringify(data) }], isError });

// The tenant comes from the token, never from a tool argument, so the model has nothing to get wrong or forge.
export function coreServer(token: string): McpServer {
  const server = new McpServer({ name: "core-banking", version: "1.0.0" });
  const guarded = (scope: Scope, fn: (tenant: ReturnType<typeof verify>["tenant"]) => unknown) => {
    try {
      return reply(fn(verify(token, scope).tenant));
    } catch (e) {
      return reply({ error: (e as Error).message }, true);
    }
  };
  const find = (tenant: Parameters<typeof coreLookup>[0], id: string) => {
    const line = coreLookup(tenant, id);
    if (!line) throw new Error("member_not_found_in_tenant");
    return parseRecord(line);
  };
  server.registerTool("get_member", { description: "Read one member's loan status from the core system", inputSchema: { memberId } }, async (a) =>
    guarded("member:read", (t) => find(t, a.memberId)));
  server.registerTool("create_payment_plan", { description: "Record a payment plan", inputSchema: { memberId, months: z.number().int().min(1).max(12), perMonthCents: z.number().int().positive() } }, async (a) =>
    guarded("plan:write", (t) => ({ planId: `PLN-${find(t, a.memberId).memberId}`, months: a.months, perMonthCents: a.perMonthCents })));
  server.registerTool("record_contact_preference", { description: "Record a stop-contact or dispute flag", inputSchema: { memberId, kind: z.enum(["cease", "dispute", "attorney"]) } }, async (a) =>
    guarded("contact:write", (t) => ({ memberId: find(t, a.memberId).memberId, kind: a.kind, recorded: true })));
  return server;
}

export type CallTool = <T>(name: string, args: Record<string, unknown>) => Promise<T>;

export async function connectCore(token: string): Promise<{ call: CallTool; tools: () => Promise<string[]>; close: () => Promise<void> }> {
  const [a, b] = InMemoryTransport.createLinkedPair();
  const client = new Client({ name: "collections-agent", version: "1.0.0" });
  const server = coreServer(token);
  await server.connect(b);
  await client.connect(a);
  return {
    call: async <T>(name: string, args: Record<string, unknown>) => {
      const res = (await client.callTool({ name, arguments: args })) as { content: { text: string }[]; isError?: boolean };
      const text = res.content[0].text;
      if (res.isError) throw new Error(text.startsWith("{") ? (JSON.parse(text).error as string) : text);
      return JSON.parse(text) as T;
    },
    tools: async () => (await client.listTools()).tools.map((t) => t.name),
    close: async () => { await client.close(); await server.close(); },
  };
}

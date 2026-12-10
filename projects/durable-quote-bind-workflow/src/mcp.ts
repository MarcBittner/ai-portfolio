import { CLASSES, premiumCents, TERMS, validate, type QuoteInput } from "./rating.ts";
import type { Workflows } from "./workflow.ts";

const QUOTE_PROPS = {
  class: { type: "string", enum: [...CLASSES] },
  state: { type: "string", description: "two-letter US state code" },
  revenue: { type: "integer", description: "annual revenue in dollars" },
  term: { type: "string", enum: [...TERMS] },
};

const TOOLS = [
  {
    name: "get_quote",
    description: "Price general liability for a small business. No side effects.",
    inputSchema: { type: "object", properties: QUOTE_PROPS, required: ["class", "state", "revenue", "term"] },
  },
  {
    name: "bind_policy",
    description: "Charge and issue the policy. Calling again with the same idempotency_key returns the same workflow and never charges twice.",
    inputSchema: {
      type: "object",
      properties: { idempotency_key: { type: "string", minLength: 8, maxLength: 64 }, ...QUOTE_PROPS },
      required: ["idempotency_key", "class", "state", "revenue", "term"],
    },
  },
  {
    name: "get_workflow",
    description: "Status and step journal of one bind workflow.",
    inputSchema: { type: "object", properties: { id: { type: "integer" } }, required: ["id"] },
  },
];

function input(a: any): QuoteInput {
  return { business: "Agent applicant", class: a.class, state: String(a.state ?? "").toUpperCase(), revenue: a.revenue, term: a.term };
}

export async function handleMcp(engine: Workflows, msg: any): Promise<object | null> {
  const reply = (result: object) => ({ jsonrpc: "2.0", id: msg.id, result });
  const text = (data: unknown, isError = false) => reply({ content: [{ type: "text", text: JSON.stringify(data) }], isError });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg?.id ?? null, error: { code, message } });
  if (msg?.jsonrpc !== "2.0" || typeof msg.method !== "string") return fail(-32600, "invalid request");
  if (msg.id === undefined) return null;
  switch (msg.method) {
    case "initialize":
      return reply({ protocolVersion: "2025-06-18", capabilities: { tools: {} }, serverInfo: { name: "quote-bind", version: "1.0.0" } });
    case "ping":
      return reply({});
    case "tools/list":
      return reply({ tools: TOOLS });
    case "tools/call": {
      const { name, arguments: args = {} } = msg.params ?? {};
      if (name === "get_quote" || name === "bind_policy") {
        const q = input(args);
        const why = validate(q);
        if (why) return text({ declined: why }, true);
        if (name === "get_quote") return text({ premium_cents: premiumCents(q), term: q.term });
        const key = args.idempotency_key;
        if (typeof key !== "string" || key.length < 8 || key.length > 64) return text({ error: "idempotency_key must be 8 to 64 characters" }, true);
        if ((await engine.list()).length >= 200) return text({ error: "demo is full; run a scenario to reset" }, true);
        const started = await engine.start(`mcp:${key}`, q);
        await engine.drain();
        const wf = await engine.get(started.id);
        return text({ workflow_id: started.id, new_workflow: started.created, status: wf?.status, steps: wf?.journal.map((j: any) => j.step) });
      }
      if (name === "get_workflow") {
        const wf = await engine.get(Number(args.id));
        return wf ? text(wf) : text({ error: "no such workflow" }, true);
      }
      return fail(-32602, "unknown tool");
    }
    default:
      return fail(-32601, "method not found");
  }
}

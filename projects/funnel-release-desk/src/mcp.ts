import { z } from "zod";
import { Refused, release } from "./app.js";
import type { Store } from "./db.js";
import { PageSpec } from "./domain.js";
import { checkRelease, passed } from "./gates.js";

const object = (properties: object, required: string[] = []) => ({ type: "object", properties, required, additionalProperties: false });
const str = (maxLength: number) => ({ type: "string", maxLength });
const cents = { type: "integer", minimum: 500, maximum: 20000 };
export const PAGE_SCHEMA = object({
  headline: str(80), subhead: str(140), bullets: { type: "array", items: str(90), minItems: 3, maxItems: 3 },
  cta: str(30), price_cents: cents, upsell_title: str(60), upsell_price_cents: cents, terms: str(200),
}, ["headline", "subhead", "bullets", "cta", "price_cents", "upsell_title", "upsell_price_cents", "terms"]);

export const TOOLS = [
  { name: "get_funnel", description: "Read the live funnel page and the merchant's guardrails", inputSchema: object({}) },
  { name: "check_release", description: "Run the release checks on a draft page without publishing", inputSchema: object({ page: PAGE_SCHEMA }, ["page"]) },
  { name: "publish_canary", description: "Publish a draft to a share of traffic. Refused unless the merchant allows agents to publish and every check passes", inputSchema: object({ page: PAGE_SCHEMA }, ["page"]) },
];

const Rpc = z.object({ jsonrpc: z.literal("2.0"), id: z.union([z.string(), z.number()]).optional(), method: z.string(), params: z.record(z.unknown()).optional() });

export function handleRpc(store: Store, ws: string, body: unknown): object | null {
  const parsed = Rpc.safeParse(body);
  if (!parsed.success) return { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid request" } };
  const { id, method, params } = parsed.data;
  if (id === undefined) return null;
  const ok = (result: object) => ({ jsonrpc: "2.0", id, result });
  const fail = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === "initialize") return ok({ protocolVersion: "2025-03-26", capabilities: { tools: {} }, serverInfo: { name: "funnel-release-desk", version: "1.0.0" } });
  if (method === "tools/list") return ok({ tools: TOOLS });
  if (method !== "tools/call") return fail(-32601, "Unknown method");

  const text = (value: unknown, isError = false) => ok({ content: [{ type: "text", text: JSON.stringify(value) }], isError });
  const name = params?.name;
  const page = (params?.arguments as { page?: unknown } | undefined)?.page;
  if (name === "get_funnel") return text({ live: store.live(ws), guardrails: store.guardrails(ws) });
  if (name === "check_release") {
    const checks = checkRelease(page, store.live(ws).page, store.guardrails(ws));
    return text({ passed: passed(checks), checks });
  }
  if (name === "publish_canary") {
    if (!store.guardrails(ws).agent_may_publish) return text({ refused: "The merchant has not allowed agents to publish" }, true);
    try {
      return text(release(store, ws, PageSpec.safeParse(page).data ?? page, "Agent"));
    } catch (e) {
      if (e instanceof Refused) return text({ refused: e.message, checks: e.detail }, true);
      throw e;
    }
  }
  return fail(-32602, "Unknown tool");
}

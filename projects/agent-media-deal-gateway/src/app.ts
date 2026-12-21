import type { IncomingMessage, ServerResponse } from "node:http";
import { ApiError, Gateway, money, type Deal, type Principal } from "./core.js";

type Json = Record<string, any>;

const v1Deal = (d: Deal) => ({ id: d.id, placement: d.placementId, impressions: d.impressions, bid_cpm: d.bidCpmMicros / 1e6, total: d.totalMicros / 1e6, status: d.status });
const v2Deal = (d: Deal) => ({ id: d.id, placementId: d.placementId, impressions: d.impressions, bidCpm: money(d.bidCpmMicros), total: money(d.totalMicros), status: d.status, bookedBy: d.principal });

export const TOOLS = [
  { name: "search_inventory", description: "List ad placements, optionally under a maximum floor CPM (micros) and with a minimum number of impressions available.", inputSchema: { type: "object", properties: { maxFloorCpmMicros: { type: "integer" }, minAvailable: { type: "integer" } } } },
  { name: "create_deal", description: "Book impressions on a placement at a bid CPM (micros). Idempotent per idempotencyKey.", inputSchema: { type: "object", required: ["idempotencyKey", "placementId", "impressions", "bidCpmMicros"], properties: { idempotencyKey: { type: "string" }, placementId: { type: "string" }, impressions: { type: "integer" }, bidCpmMicros: { type: "integer" } } } },
  { name: "get_deal", description: "Fetch a booked deal by id.", inputSchema: { type: "object", required: ["id"], properties: { id: { type: "string" } } } },
];

export const AGENT_CARD = {
  name: "Media Deal Desk", description: "Negotiates and books synthetic ad inventory for buying agents.", version: "1.0.0", url: "/a2a",
  capabilities: { streaming: true, pushNotifications: false },
  authentication: { schemes: ["Bearer"] },
  skills: [{ id: "negotiate", name: "Negotiate a bid", description: "Send a data part {skill:'negotiate', placementId, impressions, bidCpmMicros}; get accept, counter or reject." },
           { id: "book", name: "Book a deal", description: "Send {skill:'book', idempotencyKey, placementId, impressions, bidCpmMicros}." }],
};

export class App {
  tasks = new Map<string, Json>();
  constructor(public gw: Gateway) {}

  mcp(auth: string | undefined, body: Json): Json | null {
    const id = body.id ?? null;
    const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
    const err = (code: number, message: string, data?: unknown) => ({ jsonrpc: "2.0", id, error: { code, message, data } });
    try {
      switch (body.method) {
        case "initialize": return ok({ protocolVersion: "2025-03-26", serverInfo: { name: "media-deal-gateway", version: "1.0.0" }, capabilities: { tools: {} } });
        case "notifications/initialized": return null;
        case "ping": return ok({});
        case "tools/list": return ok({ tools: TOOLS });
        case "tools/call": {
          const a = body.params?.arguments ?? {};
          const name = body.params?.name;
          const text = (v: unknown, isError = false) => ok({ content: [{ type: "text", text: JSON.stringify(v) }], isError });
          if (name === "search_inventory") {
            this.gw.authenticate(auth, "read");
            return text(this.gw.search(a.maxFloorCpmMicros, a.minAvailable));
          }
          if (name === "create_deal") {
            const p = this.gw.authenticate(auth, "transact");
            try { const r = this.gw.createDeal(p, a.idempotencyKey, a); return text({ ...v2Deal(r.value), replay: r.replay }); }
            catch (e) { if (e instanceof ApiError && e.status !== 401 && e.status !== 403 && e.status !== 429) return text({ error: e.code, message: e.message }, true); throw e; }
          }
          if (name === "get_deal") {
            this.gw.authenticate(auth, "read");
            const d = this.gw.deals.get(a.id);
            return d ? text(v2Deal(d)) : text({ error: "not_found" }, true);
          }
          return err(-32602, `Unknown tool ${name}`);
        }
        default: return err(-32601, `Method not found: ${body.method}`);
      }
    } catch (e) {
      if (e instanceof ApiError) return err(-32001, e.message, { status: e.status, code: e.code });
      throw e;
    }
  }

  a2a(auth: string | undefined, body: Json): Json {
    const id = body.id ?? null;
    try {
      if (body.method === "tasks/get") {
        this.gw.authenticate(auth, "read");
        const t = this.tasks.get(body.params?.id);
        return t ? { jsonrpc: "2.0", id, result: t } : { jsonrpc: "2.0", id, error: { code: -32001, message: "Task not found" } };
      }
      if (body.method !== "message/send") return { jsonrpc: "2.0", id, error: { code: -32601, message: `Method not found: ${body.method}` } };
      const p = this.gw.authenticate(auth, "transact");
      const part = (body.params?.message?.parts ?? []).find((x: Json) => x.kind === "data");
      const d = part?.data ?? {};
      const taskId = `task_${this.tasks.size + 1}`;
      let artifact: unknown;
      let state = "completed";
      if (d.skill === "negotiate") artifact = this.gw.negotiate(p, d.placementId, d.impressions, d.bidCpmMicros);
      else if (d.skill === "book") {
        try { const r = this.gw.createDeal(p, d.idempotencyKey, d); artifact = { ...v2Deal(r.value), replay: r.replay }; }
        catch (e) { if (!(e instanceof ApiError) || e.status === 429) throw e; state = "failed"; artifact = { error: e.code, message: e.message }; }
      } else { state = "rejected"; artifact = { error: "unknown_skill", skills: AGENT_CARD.skills.map((s) => s.id) }; }
      const task = { id: taskId, kind: "task", status: { state }, artifacts: [{ name: d.skill ?? "none", parts: [{ kind: "data", data: artifact }] }] };
      this.tasks.set(taskId, task);
      return { jsonrpc: "2.0", id, result: task };
    } catch (e) {
      if (e instanceof ApiError) return { jsonrpc: "2.0", id, error: { code: -32001, message: e.message, data: { status: e.status, code: e.code } } };
      throw e;
    }
  }

  rest(method: string, path: string, query: URLSearchParams, h: Record<string, string | undefined>, body: Json): { status: number; body: unknown; headers?: Record<string, string> } {
    const m = /^\/(v1|v2)(\/.*)$/.exec(path);
    if (!m) throw new ApiError(404, "not_found", "No such route");
    const ver = m[1], sub = m[2];
    const fmt = ver === "v1" ? v1Deal : v2Deal;
    const headers: Record<string, string> = { "Api-Version": ver };
    if (ver === "v1") Object.assign(headers, { Deprecation: "true", Sunset: "Wed, 30 Jun 2027 00:00:00 GMT", Link: '</v2' + sub + '>; rel="successor-version"' });

    if (method === "GET" && sub === "/placements") {
      this.gw.authenticate(h.authorization, "read");
      const max = query.get("max_floor_cpm_micros");
      const list = this.gw.search(max ? Number(max) : undefined);
      return { status: 200, headers, body: ver === "v1" ? list.map((p) => ({ id: p.id, publisher: p.publisher, format: p.format, floor_cpm: p.floorCpmMicros / 1e6, available: p.available })) : list.map((p) => ({ id: p.id, publisher: p.publisher, format: p.format, floorCpm: money(p.floorCpmMicros), available: p.available })) };
    }
    if (method === "POST" && sub === "/deals") {
      const p = this.gw.authenticate(h.authorization, "transact");
      const input = ver === "v1"
        ? { placementId: body.placement, impressions: body.impressions, bidCpmMicros: Math.round(Number(body.bid_cpm) * 1e6) }
        : { placementId: body.placementId, impressions: body.impressions, bidCpmMicros: body.bidCpm?.amountMicros };
      const r = this.gw.createDeal(p, h["idempotency-key"], input as any);
      if (r.replay) headers["Idempotent-Replay"] = "true";
      return { status: r.replay ? 200 : 201, headers, body: fmt(r.value) };
    }
    const g = /^\/deals\/(deal_\d+)$/.exec(sub);
    if (method === "GET" && g) {
      this.gw.authenticate(h.authorization, "read");
      const d = this.gw.deals.get(g[1]);
      if (!d) throw new ApiError(404, "not_found", "No such deal");
      return { status: 200, headers, body: fmt(d) };
    }
    if (method === "POST" && sub === "/burst" && ver === "v2") {
      const p = this.gw.authenticate(h.authorization, "transact");
      const n = Math.min(Math.max(Number(body.count) || 1000, 1), 5000);
      return { status: 200, headers, body: this.gw.burstRun(p, n, body.placementId ?? "pl_news_home_300x250", Math.max(Number(body.impressionsEach) || 500, 1)) };
    }
    throw new ApiError(404, "not_found", "No such route");
  }
}

export async function readJson(req: IncomingMessage): Promise<Json> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) { size += c.length; if (size > 64_000) throw new ApiError(413, "too_large", "Body too large"); chunks.push(c as Buffer); }
  if (!chunks.length) return {};
  try { return JSON.parse(Buffer.concat(chunks).toString("utf8")); } catch { throw new ApiError(400, "bad_json", "Body is not valid JSON"); }
}

export function sendJson(res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}) {
  res.writeHead(status, { "Content-Type": "application/json", ...headers });
  res.end(JSON.stringify(body));
}
export type { Principal };

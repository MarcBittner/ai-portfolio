import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { runEvals } from "./evaluate.ts";
import { Metrics } from "./metrics.ts";
import { bedrockCompleter, gatewayCompleter, offlineCompleter } from "./providers.ts";
import { Router } from "./router.ts";
import { buildMcpServer } from "./mcp.ts";
import { PAGE } from "./ui.ts";
import type { Completer, RouteRequest } from "./types.ts";

export async function buildRouter(): Promise<Router> {
  const completers: Completer[] = [];
  const gateway = process.env.LLM_GATEWAY_URL;
  const cap = Number(process.env.MAX_TOKENS_CAP ?? 160);
  if (gateway) {
    for (const id of ["small-fast", "mid-balanced", "large-quality"]) completers.push(gatewayCompleter(id, gateway, cap));
  }
  const bedrock = await bedrockCompleter(cap);
  if (bedrock) completers.push(bedrock);
  completers.push(offlineCompleter());
  return new Router({
    completers,
    metrics: new Metrics(),
    upstreamBudget: Number(process.env.UPSTREAM_BUDGET ?? 300),
    maxTokensCap: cap,
  });
}

async function readBody(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 64_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? JSON.parse(raw) : {};
}

function send(res: ServerResponse, status: number, body: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}

function visitorOf(req: IncomingMessage): string {
  const fwd = req.headers["x-forwarded-for"];
  const v = Array.isArray(fwd) ? fwd[0] : fwd;
  return (v ?? req.socket.remoteAddress ?? "anon").split(",")[0]?.trim() ?? "anon";
}

export function startServer(router: Router, port: number) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/") return send(res, 200, PAGE, "text/html; charset=utf-8");
      if (req.method === "GET" && url.pathname === "/metrics") return send(res, 200, router.metrics.prometheus(), "text/plain; version=0.0.4");
      if (req.method === "GET" && url.pathname === "/api/metrics") {
        return send(res, 200, { ...router.metrics.snapshot(), upstreamBudget: router.budget() });
      }
      if (req.method === "GET" && url.pathname === "/v1/models") return send(res, 200, router.models());
      if (req.method === "POST" && url.pathname === "/v1/complete") {
        const body = (await readBody(req)) as Partial<RouteRequest>;
        if (typeof body.prompt !== "string" || body.prompt.length === 0) return send(res, 400, { error: "prompt required" });
        const r = await router.route({ ...body, prompt: body.prompt, visitor: visitorOf(req) });
        return send(res, 200, r);
      }
      if (url.pathname === "/eval") {
        const live = url.searchParams.get("live") === "1";
        return send(res, 200, await runEvals(router, live));
      }
      if (url.pathname === "/mcp") {
        if (req.method !== "POST") {
          return send(res, 405, { jsonrpc: "2.0", error: { code: -32000, message: "POST only (stateless streamable HTTP)" }, id: null });
        }
        const body = await readBody(req);
        const mcp = buildMcpServer(router);
        const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
        res.on("close", () => {
          void transport.close();
          void mcp.close();
        });
        await mcp.connect(transport);
        await transport.handleRequest(req, res, body);
        return;
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (!res.headersSent) send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
  server.listen(port, "0.0.0.0");
  return server;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const router = await buildRouter();
  startServer(router, Number(process.env.PORT ?? 8080));
  console.log(`agent-platform-router listening on ${process.env.PORT ?? 8080}`);
}

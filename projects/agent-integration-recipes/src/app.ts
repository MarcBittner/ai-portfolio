import { createServer, IncomingMessage, Server, ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { Step } from "./connection.js";
import { board, bump, notes, Tally, zero } from "./insights.js";
import { mcpServer, TOOLS } from "./mcp.js";
import { pick } from "./pick.js";
import { PROVIDERS, Provider, ProviderWorld } from "./providers.js";
import { recipeById, RECIPES, runRecipe, snippet } from "./recipes.js";
import { writeup } from "./writeup.js";

const PUBLIC = fileURLToPath(new URL("../../public", import.meta.url));
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
const UUID = /^[0-9a-f-]{36}$/;
const MAX_WORKSPACES = 300;

interface Workspace {
  world: ProviderWorld; steps: Step[]; tally: Record<string, Tally>; asks: string[];
  last?: { recipe: string; steps: Step[]; outcome: string };
}

class HttpError extends Error { constructor(public status: number, message: string) { super(message); } }

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new HttpError(413, "request too large");
  }
  try {
    const v = JSON.parse(raw || "{}");
    if (v && typeof v === "object") return v;
  } catch { /* falls through */ }
  throw new HttpError(400, "send a JSON object");
}

const send = (res: ServerResponse, status: number, data: unknown) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
};

export function createApp(opts: { gateway?: string } = {}): Server {
  const spaces = new Map<string, Workspace>();
  const space = (id: string): Workspace => {
    let w = spaces.get(id);
    if (w) spaces.delete(id);
    else w = { world: new ProviderWorld(), steps: [], tally: {}, asks: [] };
    spaces.set(id, w);
    if (spaces.size > MAX_WORKSPACES) spaces.delete(spaces.keys().next().value!);
    return w;
  };

  // Behind a proxy the Host header is internal, so the page says which address it was loaded from.
  const publicBase = (req: IncomingMessage) => {
    const origin = String(req.headers["x-origin"] ?? "");
    return /^https?:\/\/[a-z0-9.-]+(:\d+)?$/i.test(origin) ? origin : `http://${req.headers.host}`;
  };

  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://x");
      const path = url.pathname;
      if (path === "/health") return send(res, 200, { status: "ok" });

      if (path === "/mcp") {
        if (req.method !== "POST") throw new HttpError(405, "POST only");
        const id = url.searchParams.get("workspace") ?? "";
        if (!UUID.test(id)) throw new HttpError(400, "workspace must be the id shown on the page");
        const w = space(id);
        const mcp = mcpServer(w.world, (s) => { w.steps.push(s); if (w.steps.length > 50) w.steps.shift(); });
        const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
        res.on("close", () => { void transport.close(); void mcp.close(); });
        await mcp.connect(transport);
        return await transport.handleRequest(req, res, await body(req));
      }

      if (path.startsWith("/api/")) {
        const id = String(req.headers["x-workspace"] ?? "");
        if (!UUID.test(id)) throw new HttpError(400, "missing workspace id");
        const w = space(id);
        const mcpUrl = `${publicBase(req)}/mcp?workspace=${id}`;
        const insights = () => ({ board: board(w.tally), notes: notes(w.tally, w.asks) });

        if (path === "/api/state" && req.method === "GET") {
          return send(res, 200, {
            providers: PROVIDERS,
            recipes: RECIPES.map((r) => ({ id: r.id, title: r.title, ask: r.ask, tools: r.tools, snippet: snippet(r, mcpUrl) })),
            ...insights(),
          });
        }
        if (req.method !== "POST") throw new HttpError(404, "not found");
        const b = await body(req);

        if (path === "/api/match") {
          const text = String(b.text ?? "").trim().slice(0, 200);
          if (!text) throw new HttpError(400, "type a request first");
          const p = await pick(text, id, opts.gateway);
          if (!p.recipe) { w.asks.push(text); if (w.asks.length > 20) w.asks.shift(); }
          return send(res, 200, { ...p, ...insights() });
        }

        const recipe = recipeById(String(b.recipe ?? ""));
        if (!recipe) throw new HttpError(404, "unknown recipe");
        const tally = (w.tally[recipe.id] ??= zero());

        if (path === "/api/copy") { tally.copies++; return send(res, 200, insights()); }

        if (path === "/api/run") {
          const provider = String(b.provider ?? "") as Provider;
          w.world.grants.forEach((g, p) => { if (g.revoked) w.world.connect(p); });
          if (recipe.tools.some((t) => TOOLS[t].provider === provider)) {
            w.world.apply(provider, { expired: b.expired === true, rateLimited: b.rateLimited === true, revoked: b.revoked === true });
          }
          w.steps = [];
          const calls: { tool: string; args: Record<string, string>; ok: boolean; reply: string; steps: Step[] }[] = [];
          const client = new Client({ name: "recipe-agent", version: "0.1.0" });
          const port = (server.address() as { port: number }).port;
          await client.connect(new StreamableHTTPClientTransport(new URL(`http://127.0.0.1:${port}/mcp?workspace=${id}`)));
          let outcome: string, ok = true;
          try {
            outcome = await runRecipe(recipe, async (name, args) => {
              const from = w.steps.length;
              const r = await client.callTool({ name, arguments: args });
              const reply = (r.content as { text: string }[])[0].text;
              calls.push({ tool: name, args, ok: !r.isError, reply, steps: w.steps.slice(from) });
              if (r.isError) throw new Error(reply);
              return reply;
            });
          } catch (e) {
            ok = false;
            outcome = e instanceof Error ? e.message : String(e);
          } finally {
            await client.close();
          }
          const steps = calls.flatMap((c) => c.steps);
          tally.runs++;
          steps.forEach((s) => bump(tally, s.kind));
          w.last = { recipe: recipe.id, steps, outcome };
          return send(res, 200, { ok, outcome, calls, ...insights() });
        }

        if (path === "/api/writeup") {
          if (w.last?.recipe !== recipe.id) throw new HttpError(409, "run this recipe first");
          return send(res, 200, { markdown: writeup(recipe, mcpUrl, w.last.steps, w.last.outcome) });
        }
        throw new HttpError(404, "not found");
      }

      if (req.method !== "GET") throw new HttpError(404, "not found");
      const file = path === "/" ? "index.html" : path.slice(1);
      if (!/^(index\.html|app\.css|build\/app\.js)$/.test(file)) throw new HttpError(404, "not found");
      res.writeHead(200, { "content-type": TYPES[extname(file)], "cache-control": "no-cache" });
      res.end(await readFile(join(PUBLIC, file)));
    } catch (e) {
      const status = e instanceof HttpError ? e.status : 500;
      if (status === 500) console.error(e);
      if (!res.headersSent) send(res, status, { error: e instanceof HttpError ? e.message : "internal error" });
    }
  });
  return server;
}

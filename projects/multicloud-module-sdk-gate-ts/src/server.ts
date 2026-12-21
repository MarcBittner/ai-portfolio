import { createServer, IncomingMessage, Server, ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runAgent } from "./agent";
import { gitlabCi } from "./codegen";
import { draftFix } from "./fix";
import { handleRpc, TOOLS } from "./mcp";
import { extras, generate, runPipeline } from "./pipeline";
import { requiredFor } from "./rules";
import { BASE, byId, CHANGES } from "./spec";

const json = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<any> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 64_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  const raw = Buffer.concat(chunks).toString();
  return raw ? JSON.parse(raw) : {};
}

const view = (id: string) => {
  const c = byId(id);
  if (!c) return null;
  const fix = draftFix(c);
  return {
    change: c,
    required: requiredFor(c),
    pipeline: runPipeline(c),
    generated: generate(c),
    extras: extras(c),
    fix: { edits: fix.edits, pipelineAfter: runPipeline(fix.fixed), generatedAfter: generate(fix.fixed), extrasAfter: extras(fix.fixed) },
  };
};

export function makeServer(staticDir = join(__dirname, "static")): Server {
  const html = () => readFileSync(join(staticDir, "index.html"));
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    try {
      if (req.method === "GET" && url.pathname === "/health") return json(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return void res.end(html());
      }
      if (req.method === "GET" && url.pathname === "/api/changes") {
        return json(res, 200, { module: { name: BASE.name, version: BASE.version, inputs: Object.keys(BASE.inputs) }, gitlabCi: gitlabCi(BASE), changes: CHANGES.map((c) => ({ id: c.id, title: c.title, author: c.author, summary: c.summary, declaredBump: c.declaredBump })) });
      }
      if (req.method === "GET" && url.pathname.startsWith("/api/change/")) {
        const v = view(url.pathname.slice("/api/change/".length));
        return v ? json(res, 200, v) : json(res, 404, { error: "unknown change" });
      }
      if (req.method === "POST" && url.pathname === "/api/agent") {
        const body = await readBody(req);
        if (!byId(String(body.change_id))) return json(res, 404, { error: "unknown change" });
        return json(res, 200, await runAgent(String(body.change_id), String(req.headers["x-visitor-id"] ?? "")));
      }
      if (url.pathname === "/mcp") {
        if (req.method === "GET") return json(res, 200, { server: "module-platform", transport: "POST JSON-RPC 2.0", tools: TOOLS.map((t) => t.name) });
        if (req.method === "POST") {
          const out = handleRpc(await readBody(req));
          if (out === null) { res.writeHead(202); return void res.end(); }
          return json(res, 200, out);
        }
      }
      json(res, 404, { error: "not found" });
    } catch (e) {
      json(res, 400, { error: (e as Error).message });
    }
  });
}

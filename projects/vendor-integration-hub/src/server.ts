import { createServer, type IncomingMessage } from "node:http";
import { handle, OPENAPI } from "./api.ts";
import { Engine } from "./engine.ts";
import { PAGE } from "./ui.ts";

async function readJson(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 32_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? JSON.parse(raw) : {};
}

export function buildServer(engine: Engine) {
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    const send = (status: number, headers: Record<string, string>, body: unknown) => {
      const text = typeof body === "string" ? body : JSON.stringify(body);
      res.writeHead(status, { "content-type": "application/json", ...headers });
      res.end(text);
    };
    try {
      if (url.pathname === "/health") return send(200, {}, { ok: true, lag: engine.bus.lag });
      if (url.pathname === "/") return send(200, { "content-type": "text/html; charset=utf-8" }, PAGE);
      if (url.pathname === "/openapi.json") return send(200, {}, OPENAPI);
      let body: unknown = {};
      if (req.method === "POST" || req.method === "PUT") {
        try {
          body = await readJson(req);
        } catch {
          return send(400, { "content-type": "application/problem+json" }, { title: "Invalid request", status: 400, detail: "body must be JSON under 32 KB" });
        }
      }
      const out = handle(engine, { method: req.method ?? "GET", path: url.pathname, headers: req.headers as Record<string, string>, body });
      send(out.status, out.headers, out.body);
    } catch (e) {
      send(500, { "content-type": "application/problem+json" }, { title: "Internal error", status: 500, detail: (e as Error).message });
    }
  });
}

if (process.argv[1] === new URL(import.meta.url).pathname) {
  const engine = new Engine();
  buildServer(engine).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

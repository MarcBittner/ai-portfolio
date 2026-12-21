import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { Desk, HttpError } from "./desk";
import { SAMPLES } from "./samples";

const desks = new Map<string, Desk>();
const MIME: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };

function deskFor(req: IncomingMessage): Desk {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 64);
  let d = desks.get(id);
  if (!d) {
    d = new Desk();
    desks.set(id, d);
    if (desks.size > 200) desks.delete(desks.keys().next().value!);
  }
  return d;
}

async function body(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20000) throw new HttpError(413, "body too large");
  }
  if (!raw) return {};
  try {
    return JSON.parse(raw);
  } catch {
    throw new HttpError(400, "invalid JSON");
  }
}

function send(res: ServerResponse, status: number, data: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
}

export async function route(req: IncomingMessage, res: ServerResponse, webRoot: string) {
  const url = new URL(req.url ?? "/", "http://x");
  const path = url.pathname;
  try {
    if (path === "/health") return send(res, 200, { ok: true });
    if (path.startsWith("/api/")) {
      const key = `${req.method} ${path}`;
      if (key === "GET /api/samples") return send(res, 200, SAMPLES);
      const d = deskFor(req);
      if (key === "GET /api/state") return send(res, 200, d.state());
      if (key === "POST /api/onboard") return send(res, 200, d.onboard(await body(req)));
      if (key === "POST /api/quote") return send(res, 200, d.quote(await body(req)));
      if (key === "POST /api/payments") {
        const r = d.pay(req.headers["idempotency-key"] as string | undefined, await body(req));
        return send(res, r.duplicate ? 200 : 201, r);
      }
      if (key === "POST /api/support") return send(res, 200, d.support((await body(req)).text));
      if (key === "POST /api/reset") {
        desks.delete(String(req.headers["x-session"] ?? "anon").slice(0, 64));
        return send(res, 200, { ok: true });
      }
      const m = /^\/api\/cases\/([\w-]+)\/(approve|reject)$/.exec(path);
      if (m && req.method === "POST") return send(res, 200, d.decide(m[1], m[2] === "approve"));
      throw new HttpError(404, "not found");
    }
    const rel = normalize(path === "/" ? "/index.html" : path).replace(/^(\.\.[/\\])+/, "");
    let file = join(webRoot, rel);
    if (!file.startsWith(webRoot) || !existsSync(file)) file = join(webRoot, "index.html");
    res.writeHead(200, { "content-type": MIME[extname(file)] ?? "application/octet-stream" });
    res.end(readFileSync(file));
  } catch (e) {
    if (e instanceof HttpError) return send(res, e.status, { error: e.message });
    console.error(e);
    send(res, 500, { error: "internal error" });
  }
}

export function createApp(webRoot = join(__dirname, "..", "web")): Server {
  return createServer((req, res) => void route(req, res, webRoot));
}

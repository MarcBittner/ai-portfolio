import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { type IncomingMessage, type ServerResponse, createServer } from "node:http";
import { evaluate, plannerEval } from "./eval.ts";
import { manifests } from "./manifests.ts";
import { HttpError, Platform } from "./platform.ts";

const PAGE = readFileSync(new URL("../public/index.html", import.meta.url));
const MAX_SESSIONS = 200;

// Each visitor gets a private in-memory cluster, so one person's node failure never shows up for another.
const sessions = new Map<string, Platform>();
function session(id: string): Platform {
  let p = sessions.get(id);
  if (p) sessions.delete(id);
  else p = new Platform(id);
  sessions.set(id, p);
  if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value!);
  return p;
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4000) throw new HttpError(413, "request too large");
  }
  if (!raw) return {};
  try {
    return JSON.parse(raw) ?? {};
  } catch {
    throw new HttpError(400, "body is not JSON");
  }
}

function send(res: ServerResponse, status: number, data: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
}

export const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url ?? "/", "http://x");
    const route = `${req.method} ${url.pathname}`;
    if (route === "GET /health") return send(res, 200, { ok: true });
    if (route === "GET /") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return void res.end(PAGE);
    }
    const sid = String(req.headers["x-session"] ?? randomUUID()).slice(0, 64);
    const p = session(sid);
    const tenant = String(req.headers["x-tenant"] ?? "acme");
    const b = req.method === "POST" ? await body(req) : {};
    const str = (k: string, max = 300) => String(b[k] ?? "").slice(0, max);
    const model = b.model !== false;

    if (route === "GET /api/state") return send(res, 200, p.state(tenant));
    if (route === "GET /api/eval") return send(res, 200, evaluate());
    if (route === "POST /api/eval/planner") return send(res, 200, await plannerEval(sid));
    if (route === "GET /api/manifest") {
      const a = p.agent(tenant, url.searchParams.get("agent") ?? "");
      return send(res, 200, { yaml: manifests(a, p.plan(tenant)) });
    }
    if (route === "POST /api/agents") return send(res, 201, p.create(tenant, str("name", 40) || "agent"));
    if (route === "POST /api/run") return send(res, 200, await p.run(tenant, str("agent"), str("task"), model));
    if (route === "POST /api/decide") return send(res, 200, await p.decide(tenant, str("runId"), b.approve === true));
    if (route === "POST /api/oom") return send(res, 200, await p.oom(tenant, str("agent")));
    if (route === "POST /api/fail-node") return send(res, 200, p.failNode());
    if (route === "POST /api/incident") return send(res, 200, await p.incident(model));
    if (route === "POST /api/release") return send(res, 200, await p.release(b.bad === true));
    if (route === "POST /api/hibernate") return send(res, 200, p.hibernateIdle());
    if (route === "POST /api/reset") {
      sessions.delete(sid);
      return send(res, 200, { ok: true });
    }
    return send(res, 404, { error: "not found" });
  } catch (e) {
    if (e instanceof HttpError) return send(res, e.status, { error: e.message });
    console.error(e);
    return send(res, 500, { error: "internal error" });
  }
});

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  server.listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

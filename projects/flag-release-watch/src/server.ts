import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, normalize, sep } from "node:path";
import { runHere } from "./conformance";
import type { Demo } from "./demo";
import { DIALECTS, dialect } from "./dialects";
import { healthSql, p95Sql } from "./queries";
import { createStream } from "./stream";
import type { SqlView } from "./types";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
};

function json(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" }).end(JSON.stringify(body));
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 1000) throw new RangeError("body too large");
  }
  try {
    const parsed = JSON.parse(raw || "{}");
    if (parsed && typeof parsed === "object") return parsed;
  } catch {
    /* rejected below */
  }
  throw new RangeError("body must be a JSON object");
}

export function createApp(demo: Demo, webDir: string): Server {
  const stream = createStream(() => demo.store);
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://local");
    try {
      if (req.method === "GET") {
        if (url.pathname === "/health") return json(res, 200, { ok: true, clients: demo.clients.filter((c) => c.connected).length });
        if (url.pathname === "/api/stream") return stream(req, res);
        if (url.pathname === "/api/state") return json(res, 200, demo.state());
        if (url.pathname === "/api/conformance") return json(res, 200, await runHere());
        if (url.pathname === "/api/sql") {
          const d = dialect(url.searchParams.get("dialect") ?? "sqlite");
          const flag = url.searchParams.get("flag") ?? "new-checkout";
          if (!demo.store.get(flag)) throw new RangeError("unknown flag");
          const since = Date.now() - 60_000;
          const view: SqlView = {
            dialect: d.id,
            runsHere: d.id === "sqlite",
            sql: `${healthSql(d, flag, since)};\n\n-- p95 latency\n${p95Sql(d, flag, since)};`,
            quirks: d.quirks,
            rows: d.id === "sqlite" ? demo.warehouse.query(healthSql(d, flag, since)) : null,
          };
          return json(res, 200, view);
        }
        if (url.pathname === "/api/dialects") return json(res, 200, DIALECTS.map((d) => ({ id: d.id, label: d.label })));
        return serveFile(res, webDir, url.pathname);
      }
      if (req.method === "POST") {
        if (url.pathname === "/api/reset") {
          demo.reset();
          demo.start(streamUrl(server));
          return json(res, 200, demo.state());
        }
        if (url.pathname === "/api/fleet/cut") {
          demo.cut();
          return json(res, 200, demo.state());
        }
        const input = await body(req);
        if (url.pathname === "/api/auto") {
          demo.setAutoOff(input.on === true);
          return json(res, 200, demo.state());
        }
        const flag = /^\/api\/flags\/([a-z0-9-]+)$/.exec(url.pathname)?.[1];
        if (flag) {
          demo.store.update(flag, {
            enabled: typeof input.enabled === "boolean" ? input.enabled : undefined,
            percent: typeof input.percent === "number" ? input.percent : undefined,
          });
          return json(res, 200, demo.state());
        }
      }
      json(res, 404, { error: "not found" });
    } catch (err) {
      if (err instanceof RangeError) return json(res, 400, { error: err.message });
      console.error(err);
      json(res, 500, { error: "server error" });
    }
  });
  return server;
}

export function streamUrl(server: Server): string {
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("server is not listening");
  return `http://127.0.0.1:${address.port}/api/stream`;
}

function serveFile(res: ServerResponse, webDir: string, path: string): void {
  const file = normalize(join(webDir, path === "/" ? "index.html" : path));
  if (!file.startsWith(webDir + sep) || !existsSync(file) || !statSync(file).isFile()) return json(res, 404, { error: "not found" });
  res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(res);
}

import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, resolve } from "node:path";
import { evaluate, type Release } from "../src/core/gate.js";
import { sampleReleases } from "../src/core/sample.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

function isRelease(x: unknown): x is Release {
  const r = x as Release;
  const nums = (...n: unknown[]) => n.every((v) => typeof v === "number" && Number.isFinite(v));
  return (
    !!r &&
    ["ios", "android", "web"].includes(r.platform) &&
    typeof r.version === "string" &&
    nums(r.stage, r.sessions, r.crashFree) &&
    typeof r.rollbackReady === "boolean" &&
    Array.isArray(r.flows) &&
    r.flows.every((f) => !!f && typeof f.name === "string" && nums(f.success, f.baseline, f.p95Ms, f.p95BudgetMs)) &&
    Array.isArray(r.checks) &&
    r.checks.every((c) => !!c && ["passed", "failed", "skipped"].includes(c.status)) &&
    Array.isArray(r.staleDependencies) &&
    r.staleDependencies.every((d) => !!d && typeof d.security === "boolean")
  );
}

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readBody(req: IncomingMessage): Promise<string> {
  let body = "";
  for await (const chunk of req) {
    body += chunk;
    if (body.length > 20_000) throw new Error("too large");
  }
  return body;
}

export function createApp(staticDir: string) {
  const root = resolve(staticDir);
  return createServer(async (req, res) => {
    try {
      const path = new URL(req.url ?? "/", "http://x").pathname;
      if (path === "/health") return send(res, 200, { status: "ok" });
      if (path === "/api/releases") {
        return send(res, 200, sampleReleases().map((r) => ({ ...r, ...evaluate(r) })));
      }
      if (path === "/api/gate" && req.method === "POST") {
        let release: unknown;
        try {
          release = JSON.parse(await readBody(req));
        } catch {
          return send(res, 400, { error: "body must be JSON under 20 KB" });
        }
        if (!isRelease(release)) return send(res, 422, { error: "not a release record" });
        const result = evaluate(release);
        return send(res, 200, result);
      }
      const file = join(root, normalize(path === "/" ? "/index.html" : path));
      if (!file.startsWith(root)) return send(res, 404, { error: "not found" });
      const data = await readFile(file).catch(() => null);
      if (!data) return send(res, 404, { error: "not found" });
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(data);
    } catch {
      send(res, 500, { error: "server error" });
    }
  });
}

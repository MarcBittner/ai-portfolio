import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";
import { runBench } from "./bench.ts";
import { execute, STRATEGIES } from "./schema.ts";
import type { Strategy } from "./schema.ts";
import { runTests } from "./testrun.ts";
import { buildWorld } from "./world.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 8_192;

class TooLarge extends Error {}

async function readBody(req: IncomingMessage): Promise<string> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new TooLarge();
    chunks.push(c);
  }
  return Buffer.concat(chunks).toString("utf8");
}

export function createApp() {
  const world = buildWorld();
  let benchBusy = false;

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const file = async (res: ServerResponse, name: string, type: string) => {
    try {
      const body = await readFile(new URL(name, PUBLIC));
      res.writeHead(200, { "content-type": type, "x-content-type-options": "nosniff" });
      res.end(body);
    } catch {
      send(res, 404, { error: "not found" });
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/") return file(res, "index.html", "text/html; charset=utf-8");
      if (path === "/app.js") return file(res, "app.js", "text/javascript; charset=utf-8");
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/info") return send(res, 200, { today: world.today, vendors: world.vendors.docs.length, certificates: world.certificates.docs.length });
      if (path === "/api/bench") {
        if (benchBusy) return send(res, 429, { error: "a benchmark is already running" });
        benchBusy = true;
        try {
          return send(res, 200, await runBench(world));
        } finally {
          benchBusy = false;
        }
      }
      if (path === "/api/tests") return send(res, 200, await runTests());
    }
    if (req.method === "POST" && path === "/graphql") {
      let body: { query?: unknown; variables?: Record<string, unknown> };
      try {
        body = JSON.parse((await readBody(req)) || "{}");
      } catch (e) {
        return send(res, e instanceof TooLarge ? 413 : 400, { errors: [{ message: e instanceof TooLarge ? "request too large" : "invalid JSON" }] });
      }
      if (typeof body.query !== "string") return send(res, 400, { errors: [{ message: "query must be a string" }] });
      const header = req.headers["x-strategy"];
      const asked = (Array.isArray(header) ? header[0] : header) as Strategy | undefined;
      const strategy = asked && STRATEGIES.includes(asked) ? asked : "indexed";
      return send(res, 200, await execute(world, strategy, body.query, body.variables));
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    route(req, res).catch(() => {
      if (!res.headersSent) send(res, 500, { error: "internal error" });
      else res.end();
    });
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const port = Number(process.env.PORT ?? 8095);
  createApp().listen(port, () => console.log(`listening on ${port}`));
}

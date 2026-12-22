import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, normalize, resolve } from "node:path";
import { milestones, lines } from "./data.js";
import { aiAdoption, lineScorecards } from "./metrics.js";
import { executiveUpdate, portfolio, preview, type Decision } from "./plan.js";

const types: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
};

export function createApp(publicDir = resolve("public")): Server {
  const saved = new Map<string, Decision>();

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
    res.end(JSON.stringify(body));
  };

  const state = () => ({
    lines: lineScorecards(),
    scope: milestones,
    lineNames: lines.map(({ id, name }) => ({ id, name })),
    ...portfolio(saved),
    decisions: [...saved.values()],
    update: executiveUpdate(saved),
    ai: aiAdoption(),
  });

  const readBody = async (req: IncomingMessage): Promise<unknown> => {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 10_000) throw new Error("Request is too large.");
    }
    try {
      return JSON.parse(raw || "{}");
    } catch {
      throw new Error("Request is not valid JSON.");
    }
  };

  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0]!;
    try {
      if (path === "/health") return send(res, 200, { status: "ok" });
      if (path === "/api/state" && req.method === "GET") return send(res, 200, state());
      if (path === "/api/preview" && req.method === "POST") return send(res, 200, preview(saved, await readBody(req)));
      if (path === "/api/decisions" && req.method === "POST") {
        const { decision } = preview(saved, await readBody(req));
        saved.set(decision.milestone, decision);
        return send(res, 201, state());
      }
      if (path === "/api/reset" && req.method === "POST") {
        saved.clear();
        return send(res, 200, state());
      }
      if (path.startsWith("/api/")) return send(res, 404, { error: "Not found." });

      let file = join(publicDir, normalize(path));
      if (!file.startsWith(publicDir) || !existsSync(file) || !statSync(file).isFile()) file = join(publicDir, "index.html");
      if (!existsSync(file)) return send(res, 404, { error: "Web app is not built." });
      res.writeHead(200, { "content-type": types[extname(file)] ?? "application/octet-stream" });
      createReadStream(file).pipe(res);
    } catch (error) {
      send(res, 400, { error: error instanceof Error ? error.message : "Bad request." });
    }
  });
}

if (process.argv[1]?.endsWith("server.js")) {
  createApp().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

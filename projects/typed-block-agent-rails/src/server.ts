import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { BLOCK_TYPES } from "./blocks.js";
import { handleRpc } from "./mcp.js";
import { review, starter } from "./rails.js";
import { rank, REQUESTS } from "./scope.js";
import { run, TASKS } from "./tasks.js";

const page = readFileSync("public/index.html", "utf8");

async function json(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 100_000) throw new Error("request too large");
  }
  const data = raw ? JSON.parse(raw) : {};
  if (typeof data !== "object" || data === null || Array.isArray(data)) throw new Error("body must be a JSON object");
  return data;
}

export const server = createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(200, { ok: true });
    if (url.pathname === "/" && req.method === "GET") return send(200, page, "text/html; charset=utf-8");
    if (url.pathname === "/api/space") return send(200, { space: starter(), blockTypes: BLOCK_TYPES });
    if (url.pathname === "/api/tasks") return send(200, TASKS.map(({ id, title, brief, scope }) => ({ id, title, brief, scope })));
    if (url.pathname === "/api/run" && req.method === "POST") {
      const body = await json(req);
      const task = TASKS.find((t) => t.id === body.task);
      return task ? send(200, run(task)) : send(404, { error: "unknown_task" });
    }
    if (url.pathname === "/api/review" && req.method === "POST") {
      const b = await json(req);
      const allowed = Array.isArray(b.allowedTypes) ? b.allowedTypes.map(String) : BLOCK_TYPES;
      const scope = { allowedTypes: BLOCK_TYPES.filter((t) => allowed.includes(t)), maxOps: 5 };
      return send(200, review(starter(), scope, b.ops));
    }
    if (url.pathname === "/api/scope") {
      const budget = Math.min(40, Math.max(1, Number(url.searchParams.get("budget") ?? 13) | 0));
      return send(200, { budget, ranked: rank(REQUESTS, budget) });
    }
    if (url.pathname === "/mcp" && req.method === "POST") return send(200, handleRpc(await json(req)));
    send(404, { error: "not_found" });
  } catch (e) {
    send(400, { error: e instanceof Error ? e.message : "bad_request" });
  }
});

if (process.argv[1]?.endsWith("server.js")) server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");

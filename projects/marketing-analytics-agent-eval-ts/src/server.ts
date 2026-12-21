import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { CASES, evaluate } from "./evals.ts";
import { CANDIDATES } from "./models.ts";
import { run } from "./pipeline.ts";
import { PAGE } from "./ui.ts";

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 16_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
}

function send(res: ServerResponse, status: number, body: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}

let cached: ReturnType<typeof evaluate> | undefined;

export function startServer(port: number) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/") return send(res, 200, PAGE, "text/html; charset=utf-8");
      if (req.method === "GET" && url.pathname === "/api/models") return send(res, 200, CANDIDATES.map(({ id, costPer1k, note }) => ({ id, costPer1k, note })));
      if (req.method === "GET" && url.pathname === "/api/cases") return send(res, 200, CASES);
      if (req.method === "GET" && url.pathname === "/api/eval") {
        const candidate = url.searchParams.get("candidate") ?? "mid-balanced-v2";
        if (!CANDIDATES.some((c) => c.id === candidate)) return send(res, 400, { error: "unknown candidate" });
        if (candidate === "mid-balanced-v2") return send(res, 200, (cached ??= evaluate()));
        return send(res, 200, evaluate(candidate));
      }
      if (req.method === "POST" && url.pathname === "/api/ask") {
        const b = await readBody(req);
        const q = typeof b.question === "string" ? b.question.slice(0, 300).trim() : "";
        if (!q) return send(res, 400, { error: "question required" });
        const model = typeof b.model === "string" && b.model ? b.model : undefined;
        if (model && !CANDIDATES.some((c) => c.id === model)) return send(res, 400, { error: "unknown model" });
        return send(res, 200, run(q, { model, escalate: b.escalate !== false }));
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
  return server.listen(port);
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  startServer(port);
  console.log(`listening on ${port}`);
}

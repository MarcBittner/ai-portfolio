import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { evaluate } from "./adr.ts";
import { normalize, runScenario } from "./run.ts";
import { PAGE } from "./ui.ts";

async function readBody(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 8_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? JSON.parse(raw) : {};
}

function send(res: ServerResponse, status: number, body: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}

let running = false;

export function startServer(port: number) {
  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/") return send(res, 200, PAGE, "text/html; charset=utf-8");
      if (req.method === "POST" && url.pathname === "/api/run") {
        if (running) return send(res, 429, { error: "a run is already in progress, try again in a second" });
        running = true;
        try {
          const report = await runScenario(normalize((await readBody(req)) as never));
          return send(res, 200, { report, adrs: evaluate(report) });
        } finally {
          running = false;
        }
      }
      return send(res, 404, { error: "not found" });
    } catch (e) {
      return send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
  server.listen(port, "0.0.0.0");
  return server;
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  startServer(port);
  console.log(`move-in-service-resilience-lab on :${port}`);
}

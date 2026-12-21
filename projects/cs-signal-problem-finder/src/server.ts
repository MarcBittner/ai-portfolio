import { createServer, type ServerResponse } from "node:http";
import { buildAccounts } from "./data.ts";
import { findProblems, PM_REQUESTS, reviewRequest, runPilot } from "./analyze.ts";
import { PAGE } from "./ui.ts";

const accounts = buildAccounts();

function send(res: ServerResponse, status: number, body: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}

export function handle(method: string, path: string): { status: number; body: unknown; type?: string } {
  if (method === "GET" && path === "/health") return { status: 200, body: { ok: true } };
  if (method === "GET" && path === "/") return { status: 200, body: PAGE, type: "text/html; charset=utf-8" };
  if (method === "GET" && path === "/api/problems") return { status: 200, body: { accounts: accounts.length, problems: findProblems(accounts) } };
  if (method === "GET" && path === "/api/requests") return { status: 200, body: PM_REQUESTS };
  const review = /^\/api\/requests\/(R\d+)$/.exec(path);
  if (method === "GET" && review) {
    const v = reviewRequest(review[1] as string, accounts);
    return v ? { status: 200, body: v } : { status: 404, body: { error: "unknown request" } };
  }
  const pilot = /^\/api\/pilot\/(P\d+)$/.exec(path);
  if (method === "POST" && pilot) {
    const r = runPilot(pilot[1] as string, accounts);
    return r ? { status: 200, body: r } : { status: 404, body: { error: "unknown problem" } };
  }
  return { status: 404, body: { error: "not found" } };
}

export function startServer(port: number) {
  const server = createServer((req, res) => {
    const out = handle(req.method ?? "GET", new URL(req.url ?? "/", "http://localhost").pathname);
    send(res, out.status, out.body, out.type);
  });
  server.listen(port, "0.0.0.0");
  return server;
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  startServer(port);
  console.log(`listening on ${port}`);
}

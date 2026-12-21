import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { simulate, EXPERIMENTS } from "./ab.js";
import { HANDLERS } from "./handlers.js";
import { runPipeline } from "./pipeline.js";
import { lint, TICKETS } from "./ticket.js";

const page = readFileSync("public/index.html", "utf8");
const live = Object.fromEntries(Object.entries(HANDLERS).map(([k, f]) => [k, f(new Set())]));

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
    if (url.pathname === "/api/tickets" && req.method === "GET") return send(200, TICKETS.map((t) => ({ ...t, lint: lint(t) })));
    if (url.pathname === "/api/pipeline" && req.method === "POST") {
      const body = await json(req);
      const r = runPipeline(String(body.ticket));
      return r ? send(200, r) : send(404, { error: "unknown_ticket" });
    }
    if (url.pathname === "/api/checkout/subscription" && req.method === "POST") {
      const r = live["subscription-checkout"](await json(req));
      return send(r.status, r.body);
    }
    if (url.pathname === "/api/experiments/assign" && req.method === "POST") {
      const r = live["experiment-assignment"](await json(req));
      return send(r.status, r.body);
    }
    if (url.pathname === "/api/ab/simulate" && req.method === "GET") {
      const experiment = url.searchParams.get("experiment") ?? "checkout-annual-nudge";
      if (!EXPERIMENTS[experiment]) return send(404, { error: "unknown_experiment" });
      const n = Math.min(200_000, Math.max(100, Number(url.searchParams.get("visitors") ?? 20000) | 0));
      const base = Math.min(0.5, Math.max(0.001, Number(url.searchParams.get("base") ?? 0.04)));
      const lift = Math.min(1, Math.max(-0.5, Number(url.searchParams.get("lift") ?? 0.2)));
      const seed = Number(url.searchParams.get("seed") ?? 7) | 0;
      return send(200, simulate(experiment, n, base, lift, seed));
    }
    send(404, { error: "not_found" });
  } catch (e) {
    send(400, { error: e instanceof Error ? e.message : "bad_request" });
  }
});

if (process.argv[1]?.endsWith("server.js")) server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");

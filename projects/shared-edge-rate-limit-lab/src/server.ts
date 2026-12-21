import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage } from "node:http";
import { demoKeys, type Scope } from "./auth.ts";
import { allowedDowntimeSeconds } from "./budget.ts";
import { GlobalLimiter, type FailMode } from "./limiter.ts";
import { compose, withAuth, withNotes, withRateLimit } from "./middleware.ts";
import { cacheScenario, limitScenario, outageScenario } from "./sim.ts";
import { SharedStore } from "./store.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));
const store = new SharedStore();
let mode: FailMode = "local";
const limiter = {
  check: (...a: Parameters<GlobalLimiter["check"]>) => new GlobalLimiter(store, 3, mode).check(...a),
} as GlobalLimiter;
const chain = compose(withNotes, withAuth, withRateLimit(limiter))(async (c) => ({ status: 200, body: { path: c.path, served: true } }));

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 10_000) throw new Error("request too large");
  }
  const v = raw ? JSON.parse(raw) : {};
  if (!v || typeof v !== "object") throw new Error("body must be a JSON object");
  return v as Record<string, unknown>;
}

const send = (res: import("node:http").ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
    if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return void res.end(page);
    }
    if (req.method === "GET" && url.pathname === "/api/keys") return send(res, 200, { keys: demoKeys(), storeDown: store.down, failMode: mode });
    if (req.method === "GET" && url.pathname === "/api/limit") return send(res, 200, limitScenario());
    if (req.method === "GET" && url.pathname === "/api/outage") {
      const target = Number(url.searchParams.get("target") ?? 99.99);
      if (!(target > 90 && target < 100)) return send(res, 400, { error: "target must be between 90 and 100" });
      return send(res, 200, { monthlyBudgetSeconds: allowedDowntimeSeconds(target), runs: (["closed", "open", "local"] as FailMode[]).map((m) => outageScenario(m, target)) });
    }
    if (req.method === "GET" && url.pathname === "/api/cache") return send(res, 200, await cacheScenario());
    if (req.method === "POST" && url.pathname === "/api/store") {
      const b = await readJson(req);
      if (typeof b.down === "boolean") store.down = b.down;
      if (b.failMode === "open" || b.failMode === "closed" || b.failMode === "local") mode = b.failMode;
      return send(res, 200, { storeDown: store.down, failMode: mode });
    }
    if (req.method === "POST" && url.pathname === "/api/call") {
      const b = await readJson(req);
      const need: Scope = b.write === true ? "write" : "read";
      const r = await chain({ now: Date.now(), path: String(b.path ?? "/v1/geocode").slice(0, 80), method: need === "write" ? "POST" : "GET", apiKey: typeof b.key === "string" ? b.key : undefined, need, notes: [] });
      return send(res, r.status, r.body);
    }
    send(res, 404, { error: "not found" });
  } catch (e) {
    send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");

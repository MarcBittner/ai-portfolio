import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { HttpError, PayoutService, type GatewayMode } from "./service.ts";

const asset = (name: string) => {
  try {
    return readFileSync(new URL(`../public/${name}`, import.meta.url));
  } catch {
    return null;
  }
};
const page = asset("index.html")!;

export async function createApp() {
  const svc = await PayoutService.create();
  const latencies: number[] = [];
  const logs: Record<string, unknown>[] = [];
  const quiet = process.env.LOG_QUIET === "1";

  const send = (res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff", ...headers });
    res.end(JSON.stringify(body));
  };

  const readBody = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 8192) throw new HttpError(413, "body too large");
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      throw new HttpError(400, "body is not valid JSON");
    }
  };

  const mode = (v: unknown) => (v === "naive" ? "naive" : "safe");

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const get = req.method === "GET";
    const post = req.method === "POST";
    if (get && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    if (get && path === "/app.js") {
      const js = asset("app.js");
      if (!js) throw new HttpError(404, "front end not built: run npm run build");
      res.writeHead(200, { "content-type": "text/javascript; charset=utf-8" });
      return res.end(js);
    }
    if (get && path === "/health") return send(res, 200, { ok: true });
    svc.metrics.requests++;
    if (get && path === "/api/accounts") return send(res, 200, await svc.accounts());
    const adv = /^\/api\/accounts\/(\d{1,6})\/advance$/.exec(path);
    if (post && adv) return send(res, 200, await svc.advance(Number(adv[1])));
    const led = /^\/api\/accounts\/(\d{1,6})\/ledger$/.exec(path);
    if (get && led) return send(res, 200, await svc.ledger(Number(led[1])));
    if (post && path === "/api/payouts") {
      const b = await readBody(req);
      const r = await svc.requestPayout(Number(b.accountId), Number(b.amountCents), String(req.headers["idempotency-key"] ?? ""), mode(b.mode));
      return send(res, r.replay ? 200 : 201, r.payout, { "idempotent-replay": String(r.replay) });
    }
    if (post && path === "/api/race") {
      const b = await readBody(req);
      const count = Math.min(Math.max(Number(b.count) || 5, 2), 20);
      return send(res, 200, await svc.race(Number(b.accountId), count, Number(b.amountCents), mode(b.mode)));
    }
    if (post && path === "/api/gateway") {
      const b = await readBody(req);
      if (!["up", "down", "lost-ack"].includes(b.mode)) throw new HttpError(400, "mode must be up, down or lost-ack");
      svc.setGateway(b.mode as GatewayMode);
      return send(res, 200, { mode: svc.gatewayMode });
    }
    if (post && path === "/api/dispatch") return send(res, 200, await svc.dispatch());
    if (post && path === "/api/tick") {
      const b = await readBody(req);
      svc.tick(Math.min(Math.max(Number(b.seconds) || 30, 1), 3600));
      return send(res, 200, { now: svc.now });
    }
    if (post && path === "/api/replay-dead") return send(res, 200, await svc.replayDead());
    if (get && path === "/api/outbox") return send(res, 200, { now: svc.now, rows: await svc.outbox() });
    if (get && path === "/api/metrics") {
      const sorted = [...latencies].sort((a, b) => a - b);
      const p95 = sorted.length ? sorted[Math.floor(sorted.length * 0.95)] : 0;
      return send(res, 200, { ...(await svc.slo()), requestP95Ms: Number(p95.toFixed(2)) });
    }
    if (get && path === "/api/trace") return send(res, 200, svc.log.slice(-40).reverse());
    if (post && path === "/api/traffic") {
      const b = await readBody(req);
      return send(res, 200, await svc.traffic(Number(b.accountId) || 1, Math.min(Math.max(Number(b.count) || 10, 1), 50)));
    }
    if (get && path === "/api/release") return send(res, 200, { stable: svc.stable, candidate: svc.candidate, history: svc.releases.slice(-10).reverse(), gate: svc.candidate ? await svc.gate() : null });
    if (post && path === "/api/release/canary") {
      const b = await readBody(req);
      return send(res, 201, await svc.startCanary(b.defect === true, Number(b.percent) || 30));
    }
    if (post && path === "/api/release/evaluate") return send(res, 200, await svc.autoRollout());
    if (post && path === "/api/release/rollback") return send(res, 200, await svc.rollback("operator"));
    if (post && path === "/api/release/promote") return send(res, 200, await svc.promote());
    if (get && path === "/api/incidents") return send(res, 200, await svc.runbook());
    if (post && path === "/api/incidents/resolve") return send(res, 200, await svc.resolve());
    if (get && path === "/api/logs") return send(res, 200, logs.slice(-30).reverse());
    if (get && path === "/metrics") {
      const m = await svc.slo();
      const lines = [
        "# TYPE payout_deliveries_total counter", `payout_deliveries_total ${m.deliveries}`,
        "# TYPE payout_delivery_failures_total counter", `payout_delivery_failures_total ${m.deliveryFailures}`,
        "# TYPE payout_error_budget_burn_rate gauge", `payout_error_budget_burn_rate ${m.burnRate}`,
        "# TYPE payout_outbox_depth gauge", `payout_outbox_depth{state="pending"} ${m.outbox.pending}`, `payout_outbox_depth{state="dead"} ${m.outbox.dead}`,
        "# TYPE http_requests_total counter", `http_requests_total ${m.requests}`,
      ];
      res.writeHead(200, { "content-type": "text/plain; version=0.0.4" });
      return res.end(lines.join("\n") + "\n");
    }
    if (get && path === "/api/checks") return send(res, 200, await svc.checks());
    throw new HttpError(404, "not found");
  }

  return createServer((req, res) => {
    const start = performance.now();
    const incoming = String(req.headers["x-request-id"] ?? "");
    const requestId = /^[\w-]{1,64}$/.test(incoming) ? incoming : randomUUID();
    res.setHeader("x-request-id", requestId);
    res.on("finish", () => {
      const ms = performance.now() - start;
      latencies.push(ms);
      if (latencies.length > 500) latencies.shift();
      const line = { level: res.statusCode >= 500 ? "error" : "info", requestId, method: req.method, path: (req.url ?? "").split("?")[0], status: res.statusCode, ms: Number(ms.toFixed(1)) };
      if (!line.path.startsWith("/api/logs")) logs.push(line);
      if (logs.length > 200) logs.shift();
      if (!quiet) console.log(JSON.stringify(line));
    });
    route(req, res).catch((e) => {
      if (e instanceof HttpError) return send(res, e.status, { error: e.message });
      console.error(JSON.stringify({ level: "error", requestId, message: String(e) }));
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, "0.0.0.0", () => console.log(JSON.stringify({ listening: port })));
}

import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { HttpError, PayoutService, type GatewayMode } from "./service.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const svc = await PayoutService.create();
  const latencies: number[] = [];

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
    if (get && path === "/api/checks") return send(res, 200, await svc.checks());
    throw new HttpError(404, "not found");
  }

  return createServer((req, res) => {
    const start = performance.now();
    res.on("finish", () => {
      latencies.push(performance.now() - start);
      if (latencies.length > 500) latencies.shift();
    });
    route(req, res).catch((e) => {
      if (e instanceof HttpError) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, "0.0.0.0", () => console.log(JSON.stringify({ listening: port })));
}

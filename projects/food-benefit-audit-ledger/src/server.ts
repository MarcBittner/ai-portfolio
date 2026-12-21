import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { AuthService, FakeClock } from "./service.ts";
import { PAGE } from "./ui.ts";

let svc = fresh();

function fresh(): AuthService {
  return new AuthService(new FakeClock(Date.now()));
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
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

function send(res: ServerResponse, status: number, data: unknown): void {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(data));
}

function snapshot() {
  return {
    authorizations: [...svc.auths.values()],
    events: svc.ledger.events,
    queue: svc.queue.depth(),
    chain: svc.ledger.verify(),
    reconciliation: svc.reconcile(),
  };
}

export const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url ?? "/", "http://x");
    if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
    if (req.method === "GET" && url.pathname === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return void res.end(PAGE);
    }
    if (req.method === "GET" && url.pathname === "/api/state") return send(res, 200, snapshot());
    const packet = /^\/api\/authorizations\/([A-Z0-9-]+)\/audit-packet$/.exec(url.pathname);
    if (req.method === "GET" && packet) {
      const p = svc.auditPacket(packet[1]!);
      return p ? send(res, 200, p) : send(res, 404, { error: "unknown authorization" });
    }
    if (req.method !== "POST") return send(res, 404, { error: "not found" });
    const b = await body(req);
    if (url.pathname === "/api/authorizations") {
      const r = svc.request({
        idempotencyKey: String(req.headers["idempotency-key"] ?? ""),
        memberName: String(b.memberName ?? ""),
        plan: b.plan as "medicaid-mco",
        condition: String(b.condition ?? ""),
        meals: Number(b.meals),
        actor: "dietitian:demo",
      });
      return send(res, r.ok ? (r.replayed ? 200 : 201) : 400, r);
    }
    if (url.pathname === "/api/queue/process") return send(res, 200, svc.processOne({ crashAfterApply: b.crash === true }));
    if (url.pathname === "/api/queue/advance") {
      svc.advance(31_000);
      return send(res, 200, { advancedMs: 31_000 });
    }
    if (url.pathname === "/api/vendor/deliveries") {
      return send(res, 200, svc.vendorDelivery(String(b.authId), Number(b.meals), String(b.shipmentId)));
    }
    if (url.pathname === "/api/ledger/tamper") {
      const e = svc.ledger.events[Number(b.index ?? 1)];
      if (!e) return send(res, 400, { error: "no such event" });
      const key = Object.keys(e.data).find((k) => typeof e.data[k] === "number");
      if (key) (e.data as Record<string, number>)[key] = 999;
      return send(res, 200, { changed: `${e.type} #${e.seq}`, field: key });
    }
    if (url.pathname === "/api/reset") {
      svc = fresh();
      return send(res, 200, { ok: true });
    }
    send(res, 404, { error: "not found" });
  } catch (e) {
    send(res, 400, { error: (e as Error).message });
  }
});

if (process.argv[1]?.endsWith("server.ts")) {
  server.listen(Number(process.env.PORT ?? 8080), () => console.log("listening"));
}

import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Engine } from "./payments";
import { LedgerError } from "./ledger";
import { reconcile, providerFile } from "./recon";

const PUBLIC = join(__dirname, "..", "..", "public");
let engine = new Engine();

function body(req: IncomingMessage): Promise<any> {
  return new Promise((ok) => {
    let s = "";
    req.on("data", (c) => (s += c));
    req.on("end", () => {
      try { ok(s ? JSON.parse(s) : {}); } catch { ok({}); }
    });
  });
}

function state() {
  const b = engine.ledger.balances();
  return {
    balances: b,
    trialBalance: engine.ledger.trialBalance(),
    payments: [...engine.payments.values()],
    txns: engine.ledger.all(),
    log: engine.log,
  };
}

createServer(async (req, res) => {
  const send = (code: number, data: unknown, type = "application/json") => {
    res.writeHead(code, { "content-type": type });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const url = new URL(req.url ?? "/", "http://x");
    if (url.pathname === "/health") return send(200, { ok: true });
    if (req.method === "GET" && url.pathname === "/api/state") return send(200, state());
    if (req.method === "POST" && url.pathname === "/api/reset") { engine = new Engine(); return send(200, state()); }
    if (req.method === "POST" && url.pathname === "/api/pay") {
      const b = await body(req);
      const r = engine.pay(String(b.key), "ana", String(b.merchant ?? "cafe_bkk"), b.currency, Number(b.local));
      return send(200, { replayed: r.replayed, payment: r.payment });
    }
    if (req.method === "POST" && url.pathname === "/api/webhook") return send(200, { result: engine.webhook(await body(req)) });
    if (req.method === "POST" && url.pathname === "/api/reconcile") {
      const b = await body(req);
      return send(200, reconcile(engine, providerFile(engine, !!b.tamper)));
    }
    if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) return send(200, readFileSync(join(PUBLIC, "index.html"), "utf8"), "text/html; charset=utf-8");
    return send(404, { error: "not found" });
  } catch (e) {
    return send(e instanceof LedgerError ? 409 : 500, { error: (e as Error).message });
  }
}).listen(Number(process.env.PORT ?? 8080), () => console.log("listening"));

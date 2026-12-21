import http from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join, dirname } from "node:path";
import { Ledger, LedgerError, MIGRATIONS } from "./ledger.js";

const PUBLIC = join(dirname(fileURLToPath(import.meta.url)), "..", "public");

export function seed(ledger) {
  ledger.deposit("seed-ana", "ana", 5000);
  ledger.deposit("seed-ben", "ben", 2000);
  ledger.transfer("seed-ana-ben", "ana", "ben", 1250, "pool entry");
}

export function buildApp(ledger) {
  const routes = {
    "GET /health": () => ({ ok: true }),
    "GET /api/state": () => ({ accounts: ledger.accounts(), history: ledger.history(), reconcile: ledger.reconcile(), version: ledger.version, latest: MIGRATIONS.length }),
    "POST /api/deposit": (b) => ledger.deposit(b.key, b.account, b.cents),
    "POST /api/withdraw": (b) => ledger.withdraw(b.key, b.account, b.cents),
    "POST /api/transfer": (b) => ledger.transfer(b.key, b.from, b.to, b.cents, b.memo ?? ""),
    "POST /api/reverse": (b) => ledger.reverse(b.key, b.transferId),
    "POST /api/migrate": (b) => ({ version: ledger.migrateTo(b.version) }),
    "POST /api/corrupt": () => (ledger.corrupt(), { ok: true }),
    "POST /api/reset": () => {
      const fresh = new Ledger();
      ledger.db.close();
      ledger.db = fresh.db;
      seed(ledger);
      return { ok: true };
    },
  };

  return async (req, res) => {
    const url = new URL(req.url, "http://x");
    const send = (status, body, type = "application/json") => {
      res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
      res.end(type === "application/json" ? JSON.stringify(body) : body);
    };
    try {
      const handler = routes[`${req.method} ${url.pathname}`];
      if (handler) {
        let body = {};
        if (req.method === "POST") {
          const chunks = [];
          for await (const c of req) chunks.push(c);
          if (chunks.length) body = JSON.parse(Buffer.concat(chunks).toString() || "{}");
        }
        return send(200, handler(body));
      }
      if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html"))
        return send(200, await readFile(join(PUBLIC, "index.html")), "text/html; charset=utf-8");
      return send(404, { error: "not_found" });
    } catch (e) {
      if (e instanceof LedgerError) return send(e.status, { error: e.code, message: e.message });
      if (e instanceof SyntaxError) return send(400, { error: "bad_json", message: "request body is not JSON" });
      return send(500, { error: "internal", message: String(e.message) });
    }
  };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const ledger = new Ledger();
  seed(ledger);
  http.createServer(buildApp(ledger)).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Register, PaymentError, type Mode } from "./payments";
import { Governor, runEval, type Role } from "./ai";
import { gatewayComplete } from "./gateway";

export function createApp(register = new Register(), gov = new Governor(2400, gatewayComplete()), publicDir = join(__dirname, "..", "public")) {
  return createServer(async (rq, rs) => {
    const url = new URL(rq.url ?? "/", "http://x");
    const send = (status: number, body: unknown) => { rs.writeHead(status, { "content-type": "application/json" }); rs.end(JSON.stringify(body)); };
    if (rq.method === "GET" && (url.pathname === "/" || url.pathname === "/app.js")) {
      const index = url.pathname === "/";
      rs.writeHead(200, { "content-type": index ? "text/html; charset=utf-8" : "text/javascript" });
      return rs.end(readFileSync(join(publicDir, index ? "index.html" : "app.js")));
    }
    let raw = "";
    for await (const chunk of rq) { raw += chunk; if (raw.length > 4000) { rs.writeHead(413).end(); return; } }
    let b: Record<string, any> = {};
    try { b = raw ? JSON.parse(raw) : {}; } catch { return send(400, { error: "invalid JSON" }); }
    const route = `${rq.method} ${url.pathname}`;
    try {
      if (route === "GET /health") return send(200, { ok: true });
      if (route === "GET /api/state") return send(200, { ...register.state(), ai: gov.status(), llm: Boolean(process.env.LLM_GATEWAY_URL) });
      if (route === "POST /api/terminal") { register.setMode(b.mode as Mode); return send(200, register.state()); }
      if (route === "POST /api/network/restore") { const sent = register.restoreNetwork(); return send(200, { sent: sent.length, ...register.state() }); }
      if (route === "POST /api/charge") return send(200, register.charge(String(b.key ?? ""), String(b.ticketId ?? ""), Number(b.tipCents ?? 0)));
      if (route === "POST /api/reconcile") return send(200, register.reconcile(String(b.paymentId ?? "")));
      if (route === "POST /api/refund") return send(200, register.refund(String(b.paymentId ?? ""), String(b.key ?? ""), Number(b.cents)));
      if (route === "GET /api/receipt") return send(200, register.receipt(url.searchParams.get("payment") ?? ""));
      if (route === "POST /api/reset") { const fresh = new Register(); Object.assign(register, fresh); gov.reset(); return send(200, register.state()); }
      if (route === "POST /api/ai") {
        if (!["colorist", "guest", "manager"].includes(b.role)) return send(400, { error: "role must be colorist, guest or manager" });
        return send(200, await gov.ask(b.role as Role, String(b.input ?? "")));
      }
      if (route === "GET /api/eval") return send(200, await runEval());
      return send(404, { error: "not found" });
    } catch (e) {
      if (e instanceof PaymentError) return send(e.status, { error: e.message });
      if (e instanceof Error) return send(400, { error: e.message });
      return send(500, { error: "server error" });
    }
  });
}

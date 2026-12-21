import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { Assistant, BUDGET_MICROS, runEval, type Role } from "./assistant.js";
import { Checkout, PayError, captured, paid, refunded, subtotal, tax, total, type Mode } from "./payments.js";

interface Session { co: Checkout; ai: Assistant; seen: number }
const sessions = new Map<string, Session>();
const MAX_SESSIONS = 300;

function session(id: string): Session {
  let s = sessions.get(id);
  if (!s) {
    if (sessions.size >= MAX_SESSIONS) {
      const oldest = [...sessions.entries()].sort((a, b) => a[1].seen - b[1].seen)[0];
      if (oldest) sessions.delete(oldest[0]);
    }
    const co = new Checkout();
    s = { co, ai: new Assistant(co), seen: 0 };
    sessions.set(id, s);
  }
  s.seen = Date.now();
  return s;
}

function view(s: Session) {
  const t = s.co.ticket;
  return {
    ticket: t,
    subtotal: subtotal(t), tax: tax(t), total: total(t),
    captured: captured(t), refunded: refunded(t), paid: paid(t),
    reconcile: s.co.reconcile(),
    ai: { spentMicros: s.ai.spentMicros, budgetMicros: BUDGET_MICROS, calls: s.ai.calls },
  };
}

const page = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "index.html"), "utf8");

function send(res: ServerResponse, code: number, body: unknown, type = "application/json") {
  res.writeHead(code, { "content-type": type });
  res.end(type === "application/json" ? JSON.stringify(body) : String(body));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const c of req) {
    raw += c;
    if (raw.length > 10_000) throw new PayError(413, "body too large");
  }
  if (!raw) return {};
  try { return JSON.parse(raw) as Record<string, unknown>; } catch { throw new PayError(400, "invalid JSON"); }
}

const MODES: Mode[] = ["approve", "decline", "drop_after_approve", "offline"];
const ROLES: Role[] = ["guest", "colorist", "manager"];

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  if (url.pathname === "/health") return send(res, 200, { ok: true });
  if (url.pathname === "/" || url.pathname === "/index.html") return send(res, 200, page, "text/html; charset=utf-8");
  const sid = String(req.headers["x-session"] ?? "").slice(0, 64);
  if (!/^[\w-]{6,64}$/.test(sid)) return send(res, 400, { error: "x-session header required" });
  const s = session(sid);
  try {
    const body = req.method === "POST" ? await readJson(req) : {};
    switch (`${req.method} ${url.pathname}`) {
      case "GET /api/state": return send(res, 200, view(s));
      case "POST /api/tip": s.co.setTip(Number(body.cents)); return send(res, 200, view(s));
      case "POST /api/charge": {
        const mode = String(body.mode) as Mode;
        if (!MODES.includes(mode)) throw new PayError(400, "unknown terminal mode");
        const key = String(body.key ?? "");
        if (!key) throw new PayError(400, "key required");
        const payment = s.co.charge(mode, key);
        return send(res, 200, { payment, ...view(s) });
      }
      case "POST /api/resolve": { const payment = s.co.resolve(); return send(res, 200, { payment, ...view(s) }); }
      case "POST /api/refund": {
        const key = String(body.key ?? "");
        if (!key) throw new PayError(400, "key required");
        const refund = s.co.refund(Number(body.cents), key, body.manager === true);
        return send(res, 200, { refund, ...view(s) });
      }
      case "GET /api/receipt": return send(res, 200, s.co.receipt(), "text/plain; charset=utf-8");
      case "POST /api/ask": {
        const role = String(body.role) as Role;
        if (!ROLES.includes(role)) throw new PayError(400, "unknown role");
        const answer = s.ai.ask(role, String(body.text ?? "").slice(0, 500));
        return send(res, 200, { answer, ...view(s) });
      }
      case "GET /api/eval": return send(res, 200, runEval());
      case "POST /api/reset": sessions.delete(sid); return send(res, 200, view(session(sid)));
      default: return send(res, 404, { error: "not found" });
    }
  } catch (e) {
    if (e instanceof PayError) return send(res, e.code, { error: e.message });
    return send(res, 500, { error: "internal error" });
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 8080);
  createServer((req, res) => { void handle(req, res); }).listen(port, () => console.log(`listening on ${port}`));
}

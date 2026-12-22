import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { BUSINESSES, sampleCode } from "./business.js";
import { explain } from "./explain.js";
import { Conflict, Session } from "./session.js";

const PUBLIC = new URL("../../public/", import.meta.url);
const STATIC: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript; charset=utf-8"],
  "/style.css": ["style.css", "text/css; charset=utf-8"],
};
const sessions = new Map<string, Session>();
const MAX_SESSIONS = 500;

function sessionFor(visitor: string, businessId: string, fresh = false): Session {
  const key = `${visitor}:${businessId}`;
  let s = sessions.get(key);
  if (!s || fresh) {
    s = new Session(businessId);
    sessions.delete(key);
    sessions.set(key, s);
    if (sessions.size > MAX_SESSIONS) sessions.delete(sessions.keys().next().value as string);
  }
  return s;
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4096) throw new Error("request too large");
  }
  const parsed: unknown = raw ? JSON.parse(raw) : {};
  if (typeof parsed !== "object" || parsed === null) throw new Error("JSON object expected");
  return parsed as Record<string, unknown>;
}

const send = (res: ServerResponse, status: number, data: unknown) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
};

async function handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const path = (req.url ?? "/").split("?")[0] ?? "/";
  if (path === "/health") return send(res, 200, { ok: true });
  const file = STATIC[path];
  const read = req.method === "GET" || req.method === "HEAD";
  if (read && file) {
    res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" });
    res.end(await readFile(fileURLToPath(new URL(file[0], PUBLIC))));
    return;
  }
  if (req.method === "GET" && path === "/api/businesses") {
    return send(res, 200, BUSINESSES.map((b) => ({ id: b.id, name: b.name, trade: b.trade, city: b.city, what: b.bill.what, code: sampleCode(b) })));
  }
  if (req.method !== "POST" || !path.startsWith("/api/")) return send(res, 404, { error: "not found" });
  const b = await body(req);
  const visitor = String(req.headers["x-visitor"] ?? "");
  if (!/^[\w-]{8,64}$/.test(visitor)) return send(res, 400, { error: "visitor id required" });
  const s = sessionFor(visitor, String(b.business), path === "/api/reset");
  const code = String(b.code ?? "");
  const days = Number(b.days);
  switch (path) {
    case "/api/state":
    case "/api/reset":
      return send(res, 200, { state: s.view() });
    case "/api/quote":
      return send(res, 200, { quote: s.quote(code, days), state: s.view() });
    case "/api/explain":
      return send(res, 200, await explain(s.quote(code, days).decision));
    case "/api/pay":
      return send(res, 200, { ...s.pay(code, days, String(b.key)), state: s.view() });
    case "/api/webhook":
      return send(res, 200, { ...s.repaymentWebhook(String(b.endToEndId), String(b.loanId)), state: s.view() });
    case "/api/advance":
      s.advance(days);
      return send(res, 200, { state: s.view() });
    default:
      return send(res, 404, { error: "not found" });
  }
}

export const server = createServer((req, res) => {
  handle(req, res).catch((e: unknown) => {
    send(res, e instanceof Conflict ? 409 : 400, { error: e instanceof Error ? e.message : "bad request" });
  });
});

if (process.argv[1] === fileURLToPath(import.meta.url)) server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");

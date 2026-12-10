import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { turn, type Writer } from "./coach";
import { MEMBERS, PLANS } from "./data";
import { CANDIDATES, gate, type Candidate } from "./evals";
import { mcp } from "./mcp";
import { gatewayChat, type Chat } from "./model";

const WRITERS: Writer[] = ["template", "live", "invent"];

export function createApp(chat: Chat = gatewayChat, publicDir = join(__dirname, "..", "public")) {
  const stats = { turns: 0, escalated: 0, held: 0, redacted: 0, liveTokens: 0 };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > 8000) throw new Error("request too large");
    }
    const v = JSON.parse(data || "{}");
    if (!v || typeof v !== "object" || Array.isArray(v)) throw new Error("expected a JSON object");
    return v as Record<string, unknown>;
  };

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { status: "ok", gateway: Boolean(process.env.LLM_GATEWAY_URL) });
      if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/app.js")) {
        const file = url.pathname === "/" ? "index.html" : "app.js";
        res.writeHead(200, { "content-type": file === "index.html" ? "text/html; charset=utf-8" : "text/javascript" });
        return res.end(readFileSync(join(publicDir, file)));
      }
      if (req.method === "GET" && url.pathname === "/api/members")
        return send(res, 200, Object.values(MEMBERS).map((m) => ({ id: m.id, label: `${m.first} · ${PLANS[m.plan].name}` })));
      if (req.method === "GET" && url.pathname === "/api/stats") return send(res, 200, stats);
      if (req.method === "GET" && url.pathname === "/api/gate") {
        const c = url.searchParams.get("candidate") ?? "";
        if (!Object.hasOwn(CANDIDATES, c)) return send(res, 404, { error: "unknown candidate" });
        return send(res, 200, await gate(c as Candidate));
      }
      if (req.method === "POST" && url.pathname === "/api/chat") {
        const body = await readJson(req);
        const message = typeof body.message === "string" ? body.message.trim() : "";
        if (!message || message.length > 500) return send(res, 400, { error: "send a message of 1 to 500 characters" });
        const memberId = String(body.memberId ?? "");
        if (!Object.hasOwn(MEMBERS, memberId)) return send(res, 404, { error: "unknown member" });
        const writer = WRITERS.includes(body.writer as Writer) ? (body.writer as Writer) : "template";
        const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim();
        const out = await turn({ memberId, message, state: body.state, writer, visitor }, chat);
        stats.turns++;
        stats.escalated += out.outcome === "escalated" ? 1 : 0;
        stats.held += out.held ? 1 : 0;
        stats.redacted += out.removed.length;
        stats.liveTokens += out.tokens;
        return send(res, 200, out);
      }
      if (req.method === "POST" && url.pathname === "/mcp") {
        // The demo has no sign-in, so the session is the first synthetic member.
        return send(res, 200, mcp(MEMBERS.m1, await readJson(req)));
      }
      return send(res, 404, { error: "not found" });
    } catch (e) {
      return send(res, 400, { error: (e as Error).message });
    }
  });
}

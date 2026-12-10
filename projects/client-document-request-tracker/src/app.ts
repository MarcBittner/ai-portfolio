import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { reminder, suggest } from "./assist";
import { ITEMS } from "./engagement";
import { scorecard } from "./evals";
import { gatewayChat } from "./gateway";
import type { Chat } from "./model";

const MAX_TEXT = 4000;

export function createApp(chat: Chat = gatewayChat, publicDir = join(__dirname, "..", "public")) {
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > 4 * MAX_TEXT) throw new Error("request too large");
    }
    return JSON.parse(data || "{}") ?? {};
  };
  const files: Record<string, [string, string]> = { "/": ["index.html", "text/html; charset=utf-8"], "/app.js": ["app.js", "text/javascript; charset=utf-8"] };

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0];
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/api/scorecard") return send(res, 200, scorecard());
      if (req.method === "POST" && url.pathname === "/api/suggest") {
        const { name, text, id } = await readJson(req);
        if (typeof text !== "string" || !text.trim() || text.length > MAX_TEXT) return send(res, 400, { error: `Paste 1 to ${MAX_TEXT} characters.` });
        return send(res, 200, await suggest({ id: String(id ?? "x").slice(0, 20), name: String(name ?? "pasted.txt").slice(0, 120), text }, chat, visitor));
      }
      if (req.method === "POST" && url.pathname === "/api/reminder") {
        const body = await readJson(req);
        if (!Array.isArray(body.outstanding)) return send(res, 400, { error: "outstanding must be a list" });
        const outstanding = body.outstanding
          .filter((o) => o && ITEMS.some((i) => i.id === o.id))
          .map((o) => ({ id: String(o.id), note: String(o.note ?? "").slice(0, 200) }));
        return send(res, 200, await reminder(outstanding, body.live === true, chat, visitor));
      }
      const file = req.method === "GET" ? files[url.pathname] : undefined;
      if (file) {
        res.writeHead(200, { "content-type": file[1] });
        return res.end(readFileSync(join(publicDir, file[0])));
      }
      send(res, 404, { error: "not found" });
    } catch {
      send(res, 400, { error: "bad request" });
    }
  });
}

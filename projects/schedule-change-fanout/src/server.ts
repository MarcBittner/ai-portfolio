import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { type Channel, Desk, Rejected } from "./desk.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));
const MAX_SESSIONS = 100;
const sessions = new Map<string, Desk>();

function desk(id: string): Desk {
  const found = sessions.get(id) ?? new Desk();
  sessions.delete(id);
  sessions.set(id, found);
  if (sessions.size > MAX_SESSIONS) {
    const [oldest, evicted] = sessions.entries().next().value!;
    evicted.db.close();
    sessions.delete(oldest);
  }
  return found;
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 2000) throw new Rejected("Request too large.");
  }
  try {
    const parsed: unknown = JSON.parse(text || "{}");
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
  } catch {
    throw new Rejected("Request body is not JSON.");
  }
}

const actions: Record<string, (d: Desk, b: Record<string, unknown>) => unknown> = {
  move: (d, b) => d.move(Number(b.gameId), String(b.field), String(b.kickoff)),
  cancel: (d, b) => d.cancel(Number(b.gameId)),
  rainout: (d, b) => d.rainout(String(b.field)),
  work: (d) => d.work(),
  provider: (d, b) => d.setProvider(String(b.channel) as Channel, b.up === true),
  redeliver: (d) => d.redeliver(),
  replay: (d) => d.replayDead(),
};

function send(res: ServerResponse, status: number, data: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(data));
}

export const server = createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  try {
    if (path === "/health") return send(res, 200, { ok: true });
    if (path === "/" && (req.method === "GET" || req.method === "HEAD")) {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    const name = path.startsWith("/api/") ? path.slice(5) : "";
    const id = String(req.headers["x-session"] ?? "").slice(0, 64) || "shared";
    if (name === "state" && req.method === "GET") return send(res, 200, desk(id).state());
    if (req.method === "POST" && name === "reset") {
      sessions.get(id)?.db.close();
      sessions.delete(id);
      return send(res, 200, { state: desk(id).state() });
    }
    if (req.method === "POST" && Object.hasOwn(actions, name)) {
      const input = await body(req);
      const d = desk(id);
      const result = actions[name](d, input);
      return send(res, 200, { result, state: d.state() });
    }
    send(res, 404, { error: "Not found." });
  } catch (err) {
    if (err instanceof Rejected) return send(res, 409, { error: err.message });
    console.error(err);
    send(res, 500, { error: "Something failed on the server." });
  }
});

if (import.meta.main ?? process.argv[1]?.endsWith("server.ts")) {
  server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

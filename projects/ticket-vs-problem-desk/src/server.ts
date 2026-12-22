import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { gatewayChat, sortNote, type Chat } from "./sorter.js";

export const MAX_NOTE = 600;
const MODEL_CALLS_PER_MINUTE = 20;

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function body(req: IncomingMessage): Promise<string> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4000) throw new Error("too large");
  }
  return text;
}

export function app({ webDir, chat }: { webDir: string; chat?: Chat }): Server {
  const root = resolve(webDir);
  let recent: number[] = [];
  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (path === "/health") return send(res, 200, { status: "ok" });
    if (path === "/api/sort" && req.method === "POST") {
      let note: unknown;
      try {
        note = JSON.parse(await body(req)).note;
      } catch {
        return send(res, 400, { error: "Send JSON with a note" });
      }
      if (typeof note !== "string" || !note.trim() || note.length > MAX_NOTE) {
        return send(res, 400, { error: `Write a note of 1 to ${MAX_NOTE} characters` });
      }
      const now = Date.now();
      recent = recent.filter((t) => now - t < 60_000);
      const allowed = recent.length < MODEL_CALLS_PER_MINUTE;
      if (allowed) recent.push(now);
      const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
      return send(res, 200, await sortNote(note.trim(), visitor, allowed ? chat : undefined));
    }
    const file = resolve(join(root, path === "/" ? "index.html" : path));
    if (req.method !== "GET" || !file.startsWith(root + sep)) return send(res, 404, { error: "Not found" });
    try {
      const data = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(data);
    } catch {
      send(res, 404, { error: "Not found" });
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const gateway = process.env.LLM_GATEWAY_URL;
  app({ webDir: fileURLToPath(new URL("../web", import.meta.url)), chat: gateway ? gatewayChat(gateway) : undefined })
    .listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

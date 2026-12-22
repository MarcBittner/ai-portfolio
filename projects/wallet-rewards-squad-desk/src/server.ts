import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import type { IncomingMessage, ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { desk, parse, Refused } from "./desk.js";
import { question } from "./question.js";

const WEB = process.env.WEB_DIST ?? fileURLToPath(new URL("../web", import.meta.url));
const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
};

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function json(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += (chunk as Buffer).length;
    if (size > 10_000) throw new SyntaxError("too large");
    chunks.push(chunk as Buffer);
  }
  return JSON.parse(Buffer.concat(chunks).toString() || "{}");
}

export const server = createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  try {
    if (path === "/health") return send(res, 200, { ok: true });
    if (req.method === "POST" && path === "/api/desk") return send(res, 200, desk(parse(await json(req))));
    if (req.method === "POST" && path.startsWith("/api/question/")) {
      const result = desk(parse(await json(req))).results.find((r) => path === `/api/question/${r.id}`);
      if (!result || (result.call !== "Stop" && result.call !== "Drop")) return send(res, 404, { error: "Not found" });
      const visitor = String(req.headers["cf-connecting-ip"] ?? req.socket.remoteAddress ?? "");
      return send(res, 200, await question(result, visitor));
    }
    const file = join(WEB, normalize(path === "/" ? "/index.html" : path));
    if (req.method !== "GET" || !file.startsWith(WEB) || !statSync(file, { throwIfNoEntry: false })?.isFile()) {
      return send(res, 404, { error: "Not found" });
    }
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
    createReadStream(file).pipe(res);
  } catch (error) {
    if (error instanceof Refused) return send(res, 409, { error: error.message });
    if (error instanceof SyntaxError) return send(res, 400, { error: "Bad request" });
    console.error(error);
    send(res, 500, { error: "Something went wrong" });
  }
});

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  server.listen(Number(process.env.PORT ?? 8080));
}

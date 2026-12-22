import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { toMarkdown } from "./backlog.js";
import { advance } from "./lifecycle.js";
import { sequence } from "./plan.js";
import { classifyLocal } from "./roles.js";
import { seed } from "./seed.js";
import { isBoard } from "./validate.js";

const WEB = fileURLToPath(new URL("../web/", import.meta.url));
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

class BadRequest extends Error {}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += (chunk as Buffer).length;
    if (size > 100_000) throw new BadRequest("request too large");
    chunks.push(chunk as Buffer);
  }
  try {
    const parsed = JSON.parse(Buffer.concat(chunks).toString());
    if (typeof parsed !== "object" || parsed === null) throw new Error();
    return parsed as Record<string, unknown>;
  } catch {
    throw new BadRequest("body must be a JSON object");
  }
}

function send(res: ServerResponse, status: number, value: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(value));
}

function board(value: unknown) {
  if (!isBoard(value)) throw new BadRequest("not a valid board");
  return value;
}

async function route(req: IncomingMessage, res: ServerResponse) {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  if (req.method === "GET" && path === "/health") return send(res, 200, { ok: true });
  if (req.method === "GET" && path === "/api/seed") return send(res, 200, seed());
  if (req.method === "POST" && path === "/api/classify") {
    const { text } = await body(req);
    if (typeof text !== "string" || !text.trim() || text.length > 600) throw new BadRequest("text must be 1-600 characters");
    return send(res, 200, await classifyLocal(text, process.env.LOCAL_MODEL_URL, process.env.LOCAL_MODEL ?? "llama3.2"));
  }
  if (req.method === "POST" && ["/api/plan", "/api/advance", "/api/backlog"].includes(path)) {
    const input = await body(req);
    const b = board(input.board);
    try {
      if (path === "/api/plan") return send(res, 200, sequence(b));
      if (path === "/api/backlog") return send(res, 200, { markdown: toMarkdown(b) });
      return send(res, 200, advance(b, String(input.itemId)));
    } catch (error) {
      throw new BadRequest((error as Error).message);
    }
  }
  if (req.method === "GET") {
    const file = join(WEB, normalize(path === "/" ? "index.html" : path));
    if (file.startsWith(WEB.endsWith(sep) ? WEB : WEB + sep) && existsSync(file) && statSync(file).isFile()) {
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      createReadStream(file).pipe(res);
      return;
    }
  }
  send(res, 404, { error: "not found" });
}

export function app() {
  return createServer((req, res) => {
    route(req, res).catch((error) => {
      if (error instanceof BadRequest) return send(res, 400, { error: error.message });
      console.error(error);
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 8080);
  app().listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

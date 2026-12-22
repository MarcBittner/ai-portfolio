import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { DeskError, DeskStore } from "./desk.js";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
};

const MAX_CONCURRENT_RUNS = 3;

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 8000) throw new DeskError(413, "That is too long.");
  }
  try {
    const value = JSON.parse(text || "{}");
    if (value && typeof value === "object") return value;
  } catch {
    // falls through to the error below
  }
  throw new DeskError(400, "The request body must be a JSON object.");
}

export function buildServer(webRoot: string, store = new DeskStore()) {
  let running = 0;

  async function api(req: IncomingMessage, path: string): Promise<unknown> {
    const session = String(req.headers["x-session"] ?? "");
    if (!/^[a-z0-9-]{8,64}$/i.test(session)) throw new DeskError(400, "Missing session.");
    if (req.method === "GET" && path === "/api/desk") return store.desk(session);
    if (req.method === "POST" && path === "/api/reset") {
      store.reset(session);
      return store.desk(session);
    }
    const match = /^\/api\/tickets\/(T-\d+)(\/run|\/resolve)?$/.exec(path);
    if (!match) throw new DeskError(404, "Not found.");
    const [, id, action] = match;
    if (req.method === "GET" && !action) return store.ticket(session, id);
    if (req.method === "POST" && action === "/run") {
      const { source } = await body(req);
      if (typeof source !== "string" || source.length > 2000) throw new DeskError(400, "Send up to 2000 characters.");
      if (running >= MAX_CONCURRENT_RUNS) throw new DeskError(429, "Busy. Try again in a second.");
      running++;
      try {
        return await store.run(session, id, source);
      } finally {
        running--;
      }
    }
    if (req.method === "POST" && action === "/resolve") {
      const { reply, addRule } = await body(req);
      return store.resolve(session, id, String(reply ?? ""), addRule === true);
    }
    throw new DeskError(405, "Method not allowed.");
  }

  async function file(res: ServerResponse, path: string): Promise<void> {
    const name = path === "/" ? "index.html" : normalize(path).replace(/^([/\\.])+/, "");
    try {
      const data = await readFile(join(webRoot, name));
      res.writeHead(200, { "content-type": TYPES[extname(name)] ?? "application/octet-stream" }).end(data);
    } catch {
      res.writeHead(404).end("Not found");
    }
  }

  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    const json = (status: number, value: unknown) =>
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(value));
    try {
      if (path === "/health") json(200, { ok: true });
      else if (path.startsWith("/api/")) json(200, await api(req, path));
      else await file(res, path);
    } catch (error) {
      if (error instanceof DeskError) json(error.status, { error: error.message });
      else {
        console.error(error);
        json(500, { error: "Something went wrong." });
      }
    }
  });
}

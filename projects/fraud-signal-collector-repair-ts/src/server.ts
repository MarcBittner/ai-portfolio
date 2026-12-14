import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";
import { openDb, dropSession } from "./db.ts";
import type { Db } from "./db.ts";
import { Desk, Refused } from "./desk.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_SESSIONS = 50;
const MAX_BODY = 4096;

class TooLarge extends Error {}

async function readBody(req: IncomingMessage): Promise<string> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new TooLarge();
    chunks.push(c);
  }
  return Buffer.concat(chunks).toString("utf8");
}

export async function createApp() {
  const db: Db = await openDb();
  const desks = new Map<string, Desk>();

  const deskFor = (req: IncomingMessage): Desk => {
    const header = req.headers["x-session"];
    const sid = (Array.isArray(header) ? header[0] : header ?? "default").slice(0, 40);
    let d = desks.get(sid);
    if (d) desks.delete(sid);
    else {
      d = new Desk(db, sid);
      while (desks.size >= MAX_SESSIONS) {
        const oldest = desks.keys().next().value as string;
        desks.delete(oldest);
        void dropSession(db, oldest);
      }
    }
    desks.set(sid, d);
    return d;
  };

  const visitorOf = (req: IncomingMessage): string => {
    const fwd = req.headers["x-forwarded-for"];
    const first = (Array.isArray(fwd) ? fwd[0] : fwd ?? "").split(",")[0].trim();
    return first || req.socket.remoteAddress || "";
  };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };

  const file = async (res: ServerResponse, name: string, type: string) => {
    try {
      const body = await readFile(new URL(name, PUBLIC));
      res.writeHead(200, { "content-type": type, "x-content-type-options": "nosniff" });
      res.end(body);
    } catch {
      send(res, 404, { error: "not found" });
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/") return file(res, "index.html", "text/html; charset=utf-8");
      if (path === "/app.js") return file(res, "app.js", "text/javascript; charset=utf-8");
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/state") return send(res, 200, await deskFor(req).state());
    }
    const act = /^\/api\/(change|collect|investigate|approve|reject)$/.exec(path);
    if (req.method === "POST" && act) {
      let body: { source?: unknown };
      try {
        body = JSON.parse((await readBody(req)) || "{}");
      } catch (e) {
        if (e instanceof TooLarge) throw e;
        return send(res, 400, { error: "body is not JSON" });
      }
      if (typeof body.source !== "string") return send(res, 400, { error: "source is required" });
      const d = deskFor(req);
      try {
        const out = act[1] === "investigate" ? await d.investigate(body.source, visitorOf(req)) : await (d as unknown as Record<string, (s: string) => Promise<unknown>>)[act[1]](body.source);
        return send(res, 200, { ok: true, result: out ?? null, ...(await d.state()) });
      } catch (e) {
        if (e instanceof Refused) return send(res, 409, { error: e.message });
        throw e;
      }
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    route(req, res).catch((err) => {
      if (err instanceof TooLarge) return send(res, 413, { error: "body too large" });
      console.error(JSON.stringify({ error: String(err) }));
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const server = await createApp();
  const port = Number(process.env.PORT ?? 8091);
  server.listen(port, "0.0.0.0", () => console.log(JSON.stringify({ listening: port })));
}

import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";
import { ask } from "./ask.ts";
import { openDb } from "./db.ts";
import { gatewayChat, grounded, type Chat } from "./llm.ts";
import { Conflict, NotFound, Service } from "./service.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 4096;
class TooLarge extends Error {}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new TooLarge();
    chunks.push(c);
  }
  try {
    const v = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
    return v && typeof v === "object" ? v : {};
  } catch {
    return {};
  }
}

export async function createApp(opts: { service?: Service; chat?: Chat } = {}) {
  const svc = opts.service ?? new Service(await openDb());
  const chat = opts.chat ?? gatewayChat;

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const file = async (res: ServerResponse, name: string, type: string) => {
    try {
      res.writeHead(200, { "content-type": type, "x-content-type-options": "nosniff" });
      res.end(await readFile(new URL(name, PUBLIC)));
    } catch {
      send(res, 404, { error: "not found" });
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0].trim();
    const m = path.match(/^\/api\/donations\/(\d+)\/(matches|allocations|allocate)$/);
    const adv = path.match(/^\/api\/allocations\/(\d+)\/(advance|history)$/);
    if (req.method === "GET") {
      if (path === "/") return file(res, "index.html", "text/html; charset=utf-8");
      if (path === "/app.js") return file(res, "app.js", "text/javascript; charset=utf-8");
      if (path === "/health") return send(res, 200, { ok: true, db: "sqlite (in-process)" });
      if (path === "/api/donations") return send(res, 200, await svc.donations());
      if (path === "/api/impact") return send(res, 200, await svc.impact());
      if (m?.[2] === "matches") return send(res, 200, await svc.matches(Number(m[1])));
      if (m?.[2] === "allocations") return send(res, 200, await svc.allocations(Number(m[1])));
      if (adv?.[2] === "history") return send(res, 200, await svc.history(Number(adv[1])));
    }
    if (req.method === "POST") {
      if (m?.[2] === "allocate") return send(res, 200, await svc.allocate(Number(m[1])));
      if (adv?.[2] === "advance") return send(res, 200, await svc.advance(Number(adv[1])));
      if (path === "/api/ask") {
        const q = String((await readJson(req)).q ?? "").trim();
        if (!q) return send(res, 400, { error: "q is required" });
        return send(res, 200, await ask(svc.db, chat, q, visitor));
      }
      if (path === "/api/explain") {
        const b = await readJson(req);
        const cands = await svc.matches(Number(b.donationId));
        const c = cands.find((x) => x.charityId === Number(b.charityId));
        if (!c) return send(res, 404, { error: "not a candidate" });
        const facts = `${c.name} in ${c.city}, ${c.state} is ${c.miles} miles away with ${c.freeLbs} lbs free. ${c.checks.map((k) => k.text).join(". ")}.`;
        const r = await chat("In one or two plain sentences, say why this charity is or is not a good home for the donation. Use only the facts given.", facts, visitor, 90);
        const ok = grounded(r.text, facts);
        return send(res, 200, { text: ok ? r.text : facts, by: ok ? "model" : "built-in text", tier: r.tier, label: r.label });
      }
    }
    send(res, 404, { error: "not found" });
  }

  const server = createServer((req, res) => {
    route(req, res).catch((err) => {
      if (err instanceof TooLarge) return send(res, 413, { error: "body too large" });
      if (err instanceof NotFound) return send(res, 404, { error: err.message });
      if (err instanceof Conflict) return send(res, 409, { error: err.message });
      console.error(JSON.stringify({ error: String(err) }));
      send(res, 500, { error: "internal error" });
    });
  });
  server.on("close", () => void svc.db.close());
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const server = await createApp();
  const port = Number(process.env.PORT ?? 8092);
  server.listen(port, "0.0.0.0", () => console.log(JSON.stringify({ listening: port })));
}

import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { parseChat, type CrewImport } from "./chat.js";
import { Store, eventPage, reminders, STEPS, type Step } from "./store.js";

const store = new Store();
const imports = new Map<string, CrewImport>();
const root = resolve(process.cwd(), "public");
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".txt": "text/plain" };

function json(res: ServerResponse, code: number, body: unknown): void {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readBody(req: IncomingMessage): Promise<string> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 200_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  return Buffer.concat(chunks).toString("utf8");
}

function parseForm(s: string): Record<string, string> {
  return Object.fromEntries(new URLSearchParams(s));
}

function origin(req: IncomingMessage): string {
  const proto = (req.headers["x-forwarded-proto"] as string) ?? "http";
  return `${proto}://${req.headers.host ?? "localhost"}`;
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  const path = url.pathname;
  try {
    if (path === "/health") return json(res, 200, { ok: true });
    if (req.method === "POST" && path === "/api/session") {
      const user = "host-" + Math.random().toString(36).slice(2, 8);
      store.track(user, "signup");
      return json(res, 200, { user });
    }
    if (req.method === "POST" && path === "/api/track") {
      const b = JSON.parse(await readBody(req)) as { user?: string; step?: string };
      if (!b.user || !STEPS.includes(b.step as Step)) return json(res, 400, { error: "bad step" });
      store.track(b.user, b.step as Step);
      return json(res, 200, { ok: true });
    }
    if (req.method === "POST" && path === "/api/import") {
      const b = JSON.parse(await readBody(req)) as { user?: string; text?: string };
      if (!b.user || !b.text) return json(res, 400, { error: "text required" });
      store.track(b.user, "import_started");
      const imp = parseChat(b.text);
      if (imp.members.length === 0) return json(res, 422, { error: "No chat lines recognised. Export the chat as text and paste it as is." });
      imports.set(b.user, imp);
      store.track(b.user, "crew_imported");
      return json(res, 200, imp);
    }
    if (req.method === "POST" && path === "/api/host") {
      const b = JSON.parse(await readBody(req)) as { user?: string; title?: string; court?: string; day?: string; hour?: number };
      if (!b.user) return json(res, 400, { error: "user required" });
      const g = store.host(b.user, imports.get(b.user) ?? null, b);
      store.track(b.user, "invites_sent");
      return json(res, 200, { game: g, link: `${origin(req)}/e/${g.id}`, reminders: reminders(g) });
    }
    if (req.method === "POST" && path === "/api/finish") {
      const b = JSON.parse(await readBody(req)) as { id?: string; showed?: string[] };
      const g = store.finish(b.id ?? "", b.showed ?? []);
      return g ? json(res, 200, { game: g }) : json(res, 404, { error: "no such game" });
    }
    if (req.method === "GET" && path === "/api/funnel") return json(res, 200, store.funnel());
    const ev = /^\/e\/([a-z0-9-]+)(\/rsvp|\.json)?$/.exec(path);
    if (ev) {
      const g = store.games.get(ev[1]!);
      if (!g) {
        res.writeHead(404, { "content-type": "text/plain" });
        return void res.end("No such run");
      }
      if (ev[2] === ".json") return json(res, 200, { game: g, reminders: reminders(g) });
      if (ev[2] === "/rsvp" && req.method === "POST") {
        const f = parseForm(await readBody(req));
        const status = f.status === "out" ? "out" : "in";
        if (f.name?.trim()) store.rsvp(g.id, f.name.trim(), status);
        res.writeHead(303, { location: `/e/${g.id}` });
        return void res.end();
      }
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return void res.end(eventPage(g, origin(req)));
    }
    const file = path === "/" ? "index.html" : path.slice(1);
    const full = resolve(join(root, file));
    if (full.startsWith(root + "/") && existsSync(full)) {
      const ext = full.slice(full.lastIndexOf("."));
      res.writeHead(200, { "content-type": TYPES[ext] ?? "application/octet-stream" });
      return void res.end(readFileSync(full));
    }
    res.writeHead(404, { "content-type": "text/plain" });
    res.end("Not found");
  } catch (e) {
    json(res, 400, { error: e instanceof Error ? e.message : "bad request" });
  }
});

server.listen(Number(process.env.PORT ?? 8080), () => console.log("listening"));

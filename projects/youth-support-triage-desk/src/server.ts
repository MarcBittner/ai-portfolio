import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import type { IncomingMessage, ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { Store } from "./store.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 8192;
const MAX_SESSIONS = 50;

const ARCH = {
  decisions: [
    { title: "Rules before models", why: "A safeguarding decision must be explainable to a clinician; every route lists the rule that fired." },
    { title: "Idempotent intake", why: "A mobile client on a bad connection retries; the same key never creates a second case or a second page." },
    { title: "Message text is never logged", why: "Audit events hold length and age only; the case keeps a 60-character excerpt for the coach." },
    { title: "Escalate by age", why: "A high-risk message from under 16 goes straight to the on-call clinician." },
    { title: "Metrics and audit on the same path", why: "Counts, the p95 triage time and the event log come from the one code path that does the work." },
  ],
};

async function body(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new RangeError("too large");
    chunks.push(c);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  return raw ? JSON.parse(raw) : {};
}

function send(res: ServerResponse, status: number, data: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(data));
}

export function createApp() {
  const stores = new Map<string, Store>();
  const storeFor = (req: IncomingMessage): Store => {
    const h = req.headers["x-session"];
    const sid = (Array.isArray(h) ? h[0] : h ?? "default").slice(0, 40);
    let s = stores.get(sid);
    if (s) stores.delete(sid);
    else {
      s = new Store();
      while (stores.size >= MAX_SESSIONS) stores.delete(stores.keys().next().value as string);
    }
    stores.set(sid, s);
    return s;
  };

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    const path = url.pathname;
    try {
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/architecture") return send(res, 200, ARCH);
      if (path === "/api/messages" && req.method === "POST") {
        const b = (await body(req)) as Record<string, unknown>;
        const text = typeof b.text === "string" ? b.text : "";
        const age = Number(b.age);
        const key = typeof b.key === "string" ? b.key.slice(0, 64) : "";
        if (!text.trim() || text.length > 2000) return send(res, 400, { error: "text must be 1 to 2000 characters" });
        if (!Number.isInteger(age) || age < 13 || age > 25) return send(res, 400, { error: "age must be 13 to 25" });
        if (!key) return send(res, 400, { error: "key is required" });
        const alias = typeof b.alias === "string" ? b.alias : "";
        const r = storeFor(req).submit({ key, alias, age, text });
        return send(res, r.duplicate ? 200 : 201, r);
      }
      const store = storeFor(req);
      if (path === "/api/queue") return send(res, 200, { items: store.queue() });
      if (path === "/api/audit") return send(res, 200, { events: store.events.slice(-60).reverse() });
      if (path === "/api/metrics") return send(res, 200, store.metrics());
      if (path === "/metrics") {
        const m = store.metrics();
        res.writeHead(200, { "content-type": "text/plain" });
        return res.end(
          `triage_received_total ${m.received}\ntriage_duplicates_total ${m.duplicates}\noncall_pages_total ${m.pages}\ntriage_p95_ms ${m.p95TriageMs}\n`,
        );
      }
      const ack = path.match(/^\/api\/queue\/([\w-]+)\/ack$/);
      if (ack && req.method === "POST") {
        const item = store.acknowledge(ack[1]);
        return item ? send(res, 200, { item }) : send(res, 404, { error: "no such case" });
      }
      const file = path === "/" ? "index.html" : path.slice(1);
      if (!/^[\w.-]+$/.test(file)) return send(res, 404, { error: "not found" });
      const data = await readFile(new URL(file, PUBLIC));
      res.writeHead(200, { "content-type": file.endsWith(".js") ? "text/javascript" : file.endsWith(".css") ? "text/css" : "text/html; charset=utf-8" });
      res.end(data);
    } catch (e) {
      if (e instanceof RangeError) return send(res, 413, { error: "body too large" });
      if (e instanceof SyntaxError) return send(res, 400, { error: "invalid JSON" });
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return send(res, 404, { error: "not found" });
      console.error(JSON.stringify({ level: "error", msg: String(e) }));
      send(res, 500, { error: "internal error" });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, () => console.log(JSON.stringify({ level: "info", msg: "listening", port })));
}

import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { extname, join, normalize, sep } from "node:path";
import { CATALOGS } from "../shared/catalog.js";
import { parseDesign, quote } from "../shared/engine.js";
import { Refused, Store } from "./store.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new Refused(413, "request too large");
  }
  try {
    const parsed = JSON.parse(raw || "{}");
    if (parsed && typeof parsed === "object") return parsed;
  } catch { /* reported below */ }
  throw new Refused(400, "invalid JSON");
}

function file(res: ServerResponse, root: string, path: string) {
  let target = join(root, normalize(path));
  if (!target.startsWith(root + sep) || !existsSync(target) || !statSync(target).isFile()) target = join(root, "index.html");
  if (!existsSync(target)) return send(res, 404, { error: "not built" });
  res.writeHead(200, { "content-type": TYPES[extname(target)] ?? "application/octet-stream" });
  createReadStream(target).pipe(res);
}

export function app(store = new Store(), webRoot = join(process.cwd(), "dist")) {
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://local");
    const path = url.pathname;
    const q = (name: string) => url.searchParams.get(name) ?? "";
    try {
      if (path === "/health") return send(res, 200, { ok: true });
      if (!path.startsWith("/api/")) return file(res, webRoot, path);
      if (req.method === "GET") {
        if (path === "/api/state") return send(res, 200, { dealers: store.dealers, audit: store.audit });
        if (path === "/api/designs") return send(res, 200, store.designs(q("dealer")));
        if (path === "/api/release") return send(res, 200, store.releaseCheck(q("candidate")));
        if (path === "/api/homeowners") return send(res, 200, store.homeowners());
        if (path === "/api/export") return send(res, 200, store.exportData(q("dealer"), q("id")));
      }
      if (req.method === "POST") {
        const b = await body(req);
        const dealerId = String(b.dealerId ?? "");
        const id = String(b.id ?? "");
        if (path === "/api/quote" || path === "/api/designs") {
          let design;
          try { design = parseDesign(b.design); } catch (e) { throw new Refused(422, (e as Error).message); }
          const dealer = store.dealer(dealerId);
          if (path === "/api/quote") return send(res, 200, { ...quote(design, CATALOGS[dealer.live], dealer.markup), catalog: dealer.live });
          return send(res, 201, store.save(dealerId, design, String(b.homeowner ?? ""), String(b.room ?? "")));
        }
        if (path === "/api/release/pin") { store.pin(dealerId, id); return send(res, 200, { ok: true }); }
        if (path === "/api/release/publish") { store.publish(dealerId, String(b.candidate ?? "")); return send(res, 200, { ok: true }); }
        if (path === "/api/erase") { store.erase(dealerId, id); return send(res, 200, { ok: true }); }
        if (path === "/api/reset") { store.reset(); return send(res, 200, { ok: true }); }
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "server error" });
    }
  });
}

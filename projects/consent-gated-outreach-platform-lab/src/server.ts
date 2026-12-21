import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { Platform, TENANTS, type Channel, type Tenant } from "./platform.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export function createApp(now?: () => number) {
  const p = new Platform(now);
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const body = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let n = 0;
    for await (const c of req) { n += c.length; if (n > 8192) throw new Error("body too large"); chunks.push(c); }
    try { return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {}; } catch { throw new Error("body is not valid JSON"); }
  };
  const tenant = (v: unknown): Tenant => {
    if (!TENANTS.includes(v as Tenant)) throw new Error("unknown tenant");
    return v as Tenant;
  };

  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://x");
      const path = url.pathname;
      const get = req.method === "GET", post = req.method === "POST";
      if (get && path === "/") { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); return res.end(page); }
      if (get && path === "/health") return send(res, 200, { ok: true });
      if (get && path === "/api/state") {
        return send(res, 200, {
          people: [...p.replica.values()].map((r) => ({ id: r.id, tenant: r.tenant, version: r.version, consent: r.consent })),
          sourceVersions: Object.fromEntries([...p.source.values()].map((r) => [r.id, r.version])),
          outbox: p.outbox, drift: p.drift(), providerDown: p.providerDown, hour: p.hour, rateLimit: p.rateLimit,
        });
      }
      if (get && path === "/api/audit") return send(res, 200, p.audit.slice(-40));
      if (get && path === "/api/review") return send(res, 200, p.review());
      if (get && path === "/api/isolation") return send(res, 200, p.isolationCheck());
      if (post && path === "/api/reset") { p.reset(); return send(res, 200, { ok: true }); }
      if (post && path === "/api/source/edit") {
        const b = await body(req);
        const ev = p.edit(String(b.id), { consent: b.consent });
        return send(res, 200, { seq: ev.seq, version: ev.row.version });
      }
      if (post && path === "/api/sync") {
        const b = await body(req);
        const order = b.order === "scrambled" || b.order === "dropped" ? b.order : "ordered";
        return send(res, 200, p.deliverStream(order));
      }
      if (post && path === "/api/reconcile") return send(res, 200, p.reconcile());
      if (post && path === "/api/send") {
        const b = await body(req);
        const channel: Channel = b.channel === "sms" ? "sms" : "email";
        const key = String(req.headers["idempotency-key"] ?? "");
        if (!key) return send(res, 400, { error: "Idempotency-Key header required" });
        const r = p.send(tenant(b.tenant), String(b.id), channel, key);
        return send(res, r.status, r.body);
      }
      if (post && path === "/api/worker") return send(res, 200, p.worker());
      if (post && path === "/api/provider") { const b = await body(req); p.providerDown = Boolean(b.down); return send(res, 200, { providerDown: p.providerDown }); }
      if (post && path === "/api/hour") { const b = await body(req); p.hour = Math.max(0, Math.min(23, Number(b.hour) | 0)); return send(res, 200, { hour: p.hour }); }
      send(res, 404, { error: "not found" });
    } catch (e) {
      send(res, 400, { error: (e as Error).message });
    }
  });
}

if (process.argv[1] === new URL(import.meta.url).pathname) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

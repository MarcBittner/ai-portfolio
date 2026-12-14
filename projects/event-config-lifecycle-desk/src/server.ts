import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { ApiError, Desk, VENUES, cfgOf, diff, validate, type Config, type EventRec, type State } from "./engine.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

const view = (e: EventRec) => ({
  id: e.id,
  sponsor: e.sponsor,
  state: e.state,
  version: e.versions.length,
  sold: e.sold,
  config: cfgOf(e),
  history: e.versions.map((v, i) => ({ v: v.v, by: v.by, at: v.at, approvedBy: v.approvedBy, changes: i ? diff(e.versions[i - 1].config, v.config) : ["created"] })),
});

export function createApp(clock?: () => Date) {
  let desk = new Desk(clock);

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const readBody = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 16_384) throw new ApiError(413, "body too large");
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      throw new ApiError(400, "body is not valid JSON");
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const actor = String(req.headers["x-user"] ?? "sponsor-user");
    const get = req.method === "GET";
    const m = path.match(/^\/api\/events\/(\d+)(?:\/(\w+))?$/);
    if (get && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    if (get && path === "/health") return send(res, 200, { ok: true });
    if (get && path === "/api/state") return send(res, 200, { events: desk.events.map(view), venues: VENUES });
    if (get && path === "/api/ops") return send(res, 200, { counters: desk.counters, alerts: desk.alerts(), logs: desk.logs.slice(-25), audit: desk.audit.slice(-25) });
    if (req.method === "POST" && path === "/api/reset") {
      desk = new Desk(clock);
      return send(res, 200, { ok: true });
    }
    if (req.method === "POST" && path === "/api/events") {
      const b = await readBody(req);
      const c = b.config as Config;
      const issues = validate(c, desk.events, null, desk.clock());
      const e = desk.create(String(b.sponsor ?? "Sponsor"), c, actor);
      return send(res, 201, { event: view(e), draftIssues: issues });
    }
    if (m) {
      const id = Number(m[1]);
      if (get && !m[2]) return send(res, 200, view(desk.get(id)));
      if (req.method === "PUT" && !m[2]) {
        const b = await readBody(req);
        const e = desk.update(id, b.config as Config, Number(req.headers["if-match"]), actor, b.approvedBy ? String(b.approvedBy) : undefined);
        return send(res, 200, view(e));
      }
      if (req.method === "POST" && m[2] === "transition") {
        const b = await readBody(req);
        return send(res, 200, view(desk.transition(id, String(b.to) as State, actor)));
      }
      if (req.method === "POST" && m[2] === "sell") {
        const b = await readBody(req);
        return send(res, 200, desk.sell(id, String(b.tier), Number(b.qty), String(req.headers["idempotency-key"] ?? "")));
      }
    }
    throw new ApiError(404, "not found");
  }

  return createServer((req, res) => {
    route(req, res).catch((err) => {
      if (err instanceof ApiError) return send(res, err.status, { error: err.message, issues: err.issues });
      desk.log("error", "unhandled", { err: String(err) });
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, () => console.log(JSON.stringify({ msg: "listening", port })));
}

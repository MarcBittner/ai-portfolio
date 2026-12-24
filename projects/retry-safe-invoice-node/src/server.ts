import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { startErp } from "./erp.js";
import { gatewayChat, writeNote } from "./note.js";
import { PROPERTIES, type Settings } from "./node.js";
import { NotQueued, ORDERS, replay, runDay, view, type Run } from "./run.js";

export type App = { server: Server; close(): void };
type Options = { port: number; timeoutMs?: number; slowMs?: number; webDir?: string; gatewayUrl?: string };

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
};
const KEPT_RUNS = 100;

async function readJson(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) if ((raw += chunk).length > 2000) return null;
  try { return raw ? JSON.parse(raw) : {}; } catch { return null; }
}

const parseSettings = (body: any): Settings | null =>
  PROPERTIES.every((p) => p.options.some((o) => o.value === body?.[p.name]))
    ? (Object.fromEntries(PROPERTIES.map((p) => [p.name, body[p.name]])) as Settings)
    : null;

export async function startApp({ port, timeoutMs = 700, slowMs = 1600, webDir, gatewayUrl }: Options): Promise<App> {
  const erp = await startErp({ slowMs });
  const chat = gatewayUrl ? gatewayChat(gatewayUrl) : null;
  const runs = new Map<string, Run>();
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
    res.end(JSON.stringify(body));
  };

  async function handle(req: IncomingMessage, res: ServerResponse) {
    const path = (req.url ?? "/").split("?")[0];
    const post = req.method === "POST";
    if (path === "/health") return send(res, 200, { ok: true });
    if (path === "/api/day")
      return send(res, 200, {
        properties: PROPERTIES,
        orders: ORDERS.map(({ id, customer, amount, fault }) => ({ id, customer, amount, fault })),
      });
    if (post && path === "/api/reset") {
      // Visitors share the app: only the caller's own run is thrown away.
      const id = (await readJson(req))?.runId;
      if (runs.delete(id)) erp.forget(id);
      return send(res, 200, { ok: true });
    }
    if (post && path === "/api/runs") {
      const settings = parseSettings(await readJson(req));
      if (!settings) return send(res, 422, { error: "Unknown or missing node setting" });
      const run = await runDay(erp, settings, { timeoutMs });
      runs.set(run.id, run);
      if (runs.size > KEPT_RUNS) {
        const oldest = runs.keys().next().value!;
        runs.delete(oldest);
        erp.forget(oldest);
      }
      return send(res, 201, view(run));
    }
    const action = post && path.match(/^\/api\/runs\/([\w-]+)\/(replay|note)$/);
    if (action) {
      const run = runs.get(action[1]);
      if (!run) return send(res, 404, { error: "That run is gone. Run the day again." });
      if (action[2] === "note") {
        if (view(run).verdict === "unsafe")
          return send(res, 409, { error: "This run still bills twice or loses orders. Fix that before handing over." });
        return send(res, 200, await writeNote(chat));
      }
      const body = await readJson(req);
      const taxId = typeof body?.taxId === "string" ? body.taxId.trim() : "";
      if (!body || (taxId && !/^[A-Za-z0-9-]{4,20}$/.test(taxId)))
        return send(res, 422, { error: "Tax ID: 4 to 20 letters, digits or hyphens" });
      try {
        const result = await replay(run, String(body.orderId), taxId);
        return result.status === "created"
          ? send(res, 200, { run: view(run) })
          : send(res, 422, { run: view(run), error: `Still in the error queue: ${result.reason ?? "this order is already claimed"}` });
      } catch (e) {
        if (e instanceof NotQueued) return send(res, 409, { error: e.message });
        throw e;
      }
    }
    if (req.method === "GET" && webDir) {
      const file = normalize(path === "/" ? "/index.html" : path);
      try {
        const content = await readFile(join(webDir, file));
        res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
        return res.end(content);
      } catch {
        return send(res, 404, { error: "Not found" });
      }
    }
    send(res, 404, { error: "Not found" });
  }

  const server = createServer((req, res) => {
    handle(req, res).catch((e) => {
      console.error(e);
      if (!res.headersSent) send(res, 500, { error: "Something broke on our side" });
    });
  });
  await new Promise<void>((done) => server.listen(port, done));
  return { server, close: () => { server.closeAllConnections(); server.close(); erp.close(); } };
}

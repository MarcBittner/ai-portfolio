import { existsSync, readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { advance, approve, audit, getLot, getLots, impact, inventory, plan, shipments } from "./allocate.ts";
import { openDb, reset, TODAY } from "./db.ts";
import { explain } from "./explain.ts";
import { applyFilter, parseRequest } from "./search.ts";

const file = (name: string) => {
  const url = new URL(`../public/${name}`, import.meta.url);
  return existsSync(url) ? readFileSync(url) : null;
};

class TooLarge extends Error {}

export async function createApp() {
  const db = await openDb();
  const assets: Record<string, [Buffer | null, string]> = {
    "/": [file("index.html"), "text/html; charset=utf-8"],
    "/app.js": [file("app.js"), "text/javascript; charset=utf-8"],
  };

  // One embedded database shared by all visitors: requests that touch it run one at a time.
  let tail: Promise<unknown> = Promise.resolve();
  const locked = <T>(fn: () => Promise<T>): Promise<T> => {
    const next = tail.then(fn);
    tail = next.catch(() => {});
    return next;
  };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const read = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 8_192) throw new TooLarge();
      chunks.push(c);
    }
    return Buffer.concat(chunks).toString("utf8");
  };
  const json = (text: string): any => {
    try {
      return JSON.parse(text || "{}") ?? {};
    } catch {
      return {};
    }
  };
  const state = async () => ({
    today: TODAY,
    lots: await getLots(db),
    inventory: await inventory(db),
    shipments: await shipments(db),
    impact: await impact(db),
    audit: await audit(db),
  });

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/state") return send(res, 200, await locked(state));
      const asset = assets[path];
      if (asset?.[0]) {
        res.writeHead(200, { "content-type": asset[1] });
        return res.end(asset[0]);
      }
    }
    if (req.method === "POST") {
      const body = json(await read(req));
      if (path === "/api/search") {
        const text = String(body.text ?? "").slice(0, 300);
        const s = await parseRequest(text, body.model !== false);
        const lots = await locked(async () => applyFilter(await getLots(db), s.filter, TODAY));
        return send(res, 200, { ...s, lot_ids: lots.map((l) => l.id) });
      }
      if (path === "/api/plan") {
        const p = await locked(async () => {
          const lot = await getLot(db, String(body.lot_id));
          return lot ? plan(db, lot) : null;
        });
        if (!p) return send(res, 404, { error: "unknown lot" });
        return send(res, 200, { plan: p, note: await explain(p, body.model !== false) });
      }
      if (path === "/api/approve") {
        const out = await locked(async () => ({ ...(await approve(db, String(body.lot_id), String(body.charity_id), Number(body.units))), state: await state() }));
        return send(res, 200, out);
      }
      if (path === "/api/advance") {
        const out = await locked(async () => ({ ...(await advance(db, Number(body.id))), state: await state() }));
        return send(res, 200, out);
      }
      if (path === "/api/reset") {
        return send(res, 200, await locked(async () => (await reset(db), state())));
      }
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    const started = Date.now();
    res.on("finish", () => {
      if (req.url !== "/health") console.log(JSON.stringify({ method: req.method, path: req.url, status: res.statusCode, ms: Date.now() - started }));
    });
    route(req, res).catch((err) => {
      if (err instanceof TooLarge) return send(res, 413, { error: "body too large" });
      console.error(JSON.stringify({ error: String(err) }));
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, () => console.log(JSON.stringify({ listening: port })));
}

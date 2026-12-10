import { existsSync, readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { openDb } from "./db.ts";
import { Engine } from "./engine.ts";
import { evaluate } from "./evaluate.ts";
import { propose } from "./explain.ts";
import { ACTIONS, apply, gate, reconcile, seedDay } from "./reconcile.ts";
import { runScenario, SCENARIOS } from "./scenarios.ts";

const file = (name: string) => {
  const url = new URL(`../public/${name}`, import.meta.url);
  return existsSync(url) ? readFileSync(url) : null;
};

class TooLarge extends Error {}

export async function createApp() {
  const db = await openDb();
  const report = await evaluate(db);
  await runScenario(db, "retried-webhook", true);
  let engine = new Engine(db, "plan");
  let day = await seedDay(db);
  const escalated = new Set<string>();
  const assets: Record<string, [Buffer | null, string]> = {
    "/": [file("index.html"), "text/html; charset=utf-8"],
    "/app.js": [file("app.js"), "text/javascript; charset=utf-8"],
  };

  // One embedded database shared by all visitors: run requests that touch it one at a time.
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
      if (size > 16_384) throw new TooLarge();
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

  const find = async (key: unknown) => (await reconcile(db, escalated)).differences.find((d) => d.key === key);

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      const asset = assets[path];
      if (asset?.[0]) {
        res.writeHead(200, { "content-type": asset[1] });
        return res.end(asset[0]);
      }
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/scenarios") return send(res, 200, SCENARIOS.map(({ run, ...s }) => s));
      if (path === "/api/eval") return send(res, 200, report);
      if (path === "/api/reconciliation") return send(res, 200, await locked(() => reconcile(db, escalated)));
    }
    if (req.method === "POST") {
      const body = await read(req);
      if (path === "/webhooks/payments") {
        const out = await locked(async () => {
          // Cap what outside callers can pile up between scenario resets.
          if ((await engine.trace()).length >= 200) return { status: 429, result: "demo is full; run a scenario to reset" };
          return engine.receive(body, String(req.headers["x-signature"] ?? ""));
        });
        return send(res, out.status, { result: out.result });
      }
      if (path === "/api/run") {
        const { scenario, safe } = json(body);
        const out = await locked(async () => {
          const ran = await runScenario(db, String(scenario), safe !== false);
          if (ran) engine = ran.engine;
          return ran;
        });
        return out ? send(res, 200, out.result) : send(res, 404, { error: "unknown scenario" });
      }
      if (path === "/api/explain") {
        const { key, model } = json(body);
        const d = await locked(() => find(key));
        if (!d) return send(res, 404, { error: "that difference is already resolved" });
        const p = await propose(d, model !== false);
        return send(res, 200, { ...p, gate: gate(d, p.action) });
      }
      if (path === "/api/approve") {
        const { key, action } = json(body);
        if (!ACTIONS.includes(action)) return send(res, 400, { error: "unknown action" });
        const out = await locked(async () => {
          const d = await find(key);
          if (!d) return { applied: false, why: "that difference is already resolved", reconciliation: await reconcile(db, escalated) };
          return { ...(await apply(day, d, action, escalated)), reconciliation: await reconcile(db, escalated) };
        });
        return send(res, 200, out);
      }
      if (path === "/api/reset-day") {
        const out = await locked(async () => {
          day = await seedDay(db);
          escalated.clear();
          return reconcile(db, escalated);
        });
        return send(res, 200, out);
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

import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { cutover } from "./cutover.ts";
import { openDb, resetDb } from "./db.ts";
import { evaluate } from "./evaluate.ts";
import { CHANGES, explain, runGate } from "./gate.ts";
import { intake } from "./intake.ts";
import { handleMcp } from "./mcp.ts";
import { runScenario, SCENARIOS } from "./scenarios.ts";
import { Workflows } from "./workflow.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const db = await openDb();
  const report = await evaluate(db);
  await resetDb(db);
  let live = new Workflows(db);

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

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return res.end(page);
      }
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/scenarios") return send(res, 200, SCENARIOS.map(({ faults, ...s }) => s));
      if (path === "/api/changes") return send(res, 200, CHANGES.map(({ cfg, ...c }) => c));
      if (path === "/api/eval") return send(res, 200, report);
    }
    if (req.method === "POST") {
      const body = json(await read(req));
      if (path === "/api/intake") {
        const text = String(body.text ?? "").slice(0, 600);
        if (!text.trim()) return send(res, 400, { error: "describe the business first" });
        return send(res, 200, await intake(text, body.model !== false));
      }
      if (path === "/api/run") {
        const out = await locked(async () => {
          const r = await runScenario(db, String(body.scenario));
          live = new Workflows(db);
          return r;
        });
        return out ? send(res, 200, out) : send(res, 404, { error: "unknown scenario" });
      }
      if (path === "/api/gate") {
        const out = await locked(async () => {
          const r = await runGate(db, String(body.change));
          live = new Workflows(db);
          return r;
        });
        if (!out) return send(res, 404, { error: "unknown change" });
        return send(res, 200, { ...out, explanation: await explain(out, body.model !== false) });
      }
      if (path === "/api/cutover") {
        const out = await locked(async () => {
          const r = await cutover(db, Number(body.percent ?? 0));
          live = new Workflows(db);
          return r;
        });
        return send(res, 200, out);
      }
      if (path === "/mcp") {
        const out = await locked(() => handleMcp(live, body));
        if (out) return send(res, 200, out);
        res.writeHead(202);
        return res.end();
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

class TooLarge extends Error {}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, () => console.log(JSON.stringify({ listening: port })));
}

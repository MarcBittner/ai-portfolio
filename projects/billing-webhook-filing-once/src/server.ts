import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { openDb } from "./db.ts";
import { Engine } from "./engine.ts";
import { evaluate } from "./evaluate.ts";
import { handleMcp } from "./mcp.ts";
import { runScenario, SCENARIOS } from "./scenarios.ts";
import { ACTIONS, approve, gate, propose } from "./triage.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const db = await openDb();
  const report = await evaluate(db);
  await runScenario(db, "replay", true);
  let engine = new Engine(db);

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
      if (path === "/api/scenarios") return send(res, 200, SCENARIOS.map(({ run, ...s }) => s));
      if (path === "/api/eval") return send(res, 200, report);
      if (path === "/v1/filings") return send(res, 200, { data: await locked(() => engine.filings()) });
    }
    if (req.method === "POST") {
      const body = await read(req);
      if (path === "/webhooks/billing") {
        const out = await locked(async () => {
          // Each visitor run resets the data, so cap what outside callers can pile up between runs.
          if ((await engine.filings()).length >= 200) return { status: 429, result: "demo is full; run a scenario to reset" };
          const received = await engine.receive(body, String(req.headers["x-signature"] ?? ""));
          await engine.drain();
          return received;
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
      if (path === "/api/triage") {
        const { model } = json(body);
        const dead = (await locked(() => engine.filings())).find((f) => f.status === "dead");
        if (!dead) return send(res, 409, { error: "nothing on the dead-letter list; run the Bad tax id scenario" });
        const proposal = await propose(dead, model !== false);
        return send(res, 200, { filing: dead.id, ...proposal, gate: gate(dead, proposal.action) });
      }
      if (path === "/api/approve") {
        const { filing, action } = json(body);
        if (!ACTIONS.includes(action)) return send(res, 400, { error: "unknown action" });
        const out = await locked(async () => ({
          ...(await approve(engine, Number(filing), action)),
          returns: await engine.returnsAtAuthority(),
          filings: await engine.filings(),
        }));
        return send(res, 200, out);
      }
      if (path === "/mcp") {
        const out = await locked(() => handleMcp(engine, json(body)));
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

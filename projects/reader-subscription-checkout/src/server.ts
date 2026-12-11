import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { failureTable, openDb, runScenario, SCENARIOS, type Fault } from "./flow.ts";
import { rfc } from "./rfc.ts";
import { dashboard, DESIGNS, PROFILES, SLO } from "./sim.ts";
import { facts, summarize, type Summary } from "./summary.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const db = await openDb();
  const failures = await failureTable(db);
  const results = dashboard();
  const board = { designs: DESIGNS, profiles: PROFILES, slo: SLO, results };

  // One embedded database shared by all visitors: run scenarios one at a time.
  let tail: Promise<unknown> = Promise.resolve();
  const locked = <T>(fn: () => Promise<T>): Promise<T> => {
    const next = tail.then(fn);
    tail = next.catch(() => {});
    return next;
  };

  // The model runs on a small shared CPU box: one call at a time, and a good answer is reused for ten minutes.
  let cached: { at: number; value: Promise<Summary> } | null = null;
  const modelSummary = () => {
    if (!cached || Date.now() - cached.at > 600_000) {
      const value = summarize("model");
      cached = { at: Date.now(), value };
      value.then((v) => {
        if (!v.source.startsWith("model") && !v.rejected && cached?.value === value) cached = null;
      });
    }
    return cached.value;
  };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };

  const body = async (req: IncomingMessage): Promise<any> => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 4096) return {};
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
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
      if (path === "/api/scenarios") return send(res, 200, SCENARIOS);
      if (path === "/api/failures") return send(res, 200, failures);
      if (path === "/api/dashboard") return send(res, 200, board);
      if (path === "/api/rfc") return send(res, 200, rfc(results));
    }
    if (req.method === "POST") {
      const input = await body(req);
      if (path === "/api/run") {
        const scenario = SCENARIOS.find((s) => s.id === input.scenario);
        if (!scenario) return send(res, 400, { error: "unknown scenario" });
        return send(res, 200, await locked(() => runScenario(db, scenario.id as Fault, input.safe !== false)));
      }
      if (path === "/api/summary") {
        const out = input.mode === "bad" ? await summarize("bad") : await modelSummary();
        return send(res, 200, { ...out, facts: facts(results) });
      }
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    route(req, res).catch((err) => {
      console.error(err);
      if (!res.headersSent) send(res, 500, { error: "internal error" });
    });
  });
}

if (import.meta.filename === process.argv[1]) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, () => console.log(`listening on ${port}`));
}

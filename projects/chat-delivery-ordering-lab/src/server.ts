import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { ALL_OFF, ALL_ON } from "./chat.ts";
import { openDb } from "./db.ts";
import { evaluate } from "./evaluate.ts";
import { comparePlans, type Plans } from "./queryplan.ts";
import { SCENARIOS, simulate } from "./sim.ts";
import { classify, REPORTS, rules, verdict } from "./triage.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

class TooLarge extends Error {}

export async function createApp() {
  const db = await openDb();
  const report = await evaluate(db, 40);
  let plans: Promise<Plans> | undefined;
  const metrics = { runs: 0, triage_model: 0, triage_rules: 0 };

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

  const read = async (req: IncomingMessage): Promise<any> => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 4096) throw new TooLarge();
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      return {};
    }
  };

  const find = (id: unknown) => SCENARIOS.find((s) => s.id === id);

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return res.end(page);
      }
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/metrics") return send(res, 200, metrics);
      if (path === "/api/scenarios") return send(res, 200, { scenarios: SCENARIOS, reports: REPORTS.map((r) => r.text) });
      if (path === "/api/eval") return send(res, 200, report);
      if (path === "/api/query-plan") {
        plans ??= comparePlans().catch((err) => {
          plans = undefined;
          throw err;
        });
        return send(res, 200, await plans);
      }
    }
    if (req.method === "POST" && path === "/api/run") {
      const scenario = find((await read(req)).scenario);
      if (!scenario) return send(res, 404, { error: "unknown scenario" });
      const out = await locked(async () => ({
        unguarded: await simulate(db, ALL_OFF, scenario.faults),
        guarded: await simulate(db, ALL_ON, scenario.faults),
      }));
      metrics.runs++;
      return send(res, 200, out);
    }
    if (req.method === "POST" && path === "/api/triage") {
      const body = await read(req);
      const scenario = find(body.scenario);
      const text = String(body.report ?? "").trim().slice(0, 300);
      if (!scenario || !text) return send(res, 400, { error: "scenario and report are required" });
      const found = await classify(text, body.model !== false);
      metrics[found.source.startsWith("keyword") ? "triage_rules" : "triage_model"]++;
      const run = await locked(() => simulate(db, ALL_OFF, scenario.faults));
      return send(res, 200, { ...found, rulesCause: rules(text), ...verdict(found.cause, run.checks) });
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

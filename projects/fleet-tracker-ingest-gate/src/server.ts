import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { CONTRACT_V1 } from "./contract.js";
import { recordedCorpus } from "./fleet.js";
import { snapshot, start } from "./pipeline.js";
import { parseContract, PROPOSALS, review } from "./review.js";
import { migrate, open } from "./store.js";

const page = readFileSync(new URL("../public/index.html", import.meta.url));
const pool = open(process.env.DATABASE_URL ?? "postgres://app@127.0.0.1:5432/app");
await migrate(pool);
const pipeline = await start(pool, process.env.AMQP_URL ?? "amqp://127.0.0.1:5672");
await pipeline.reset();
await pipeline.sendTraffic();

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 20_000) throw new Error("Request too large.");
  }
  return text ? JSON.parse(text) : {};
}

function json(res: ServerResponse, status: number, value: unknown) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(value));
}

let queue: Promise<unknown> = Promise.resolve();
/** Actions run one at a time, so a reset cannot wipe traffic sent just after it. */
function inTurn<T>(work: () => Promise<T>): Promise<T> {
  const next = queue.then(work, work);
  queue = next.catch(() => {});
  return next;
}

async function route(req: IncomingMessage, res: ServerResponse) {
  const key = `${req.method} ${new URL(req.url ?? "/", "http://x").pathname}`;
  switch (key) {
    case "GET /":
    case "HEAD /":
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    case "GET /health":
      await pool.query("SELECT 1");
      await pipeline.depth();
      return json(res, 200, { ok: true });
    case "GET /metrics": {
      const s = await snapshot(pool, pipeline);
      res.writeHead(200, { "content-type": "text/plain; version=0.0.4" });
      return res.end(
        Object.entries(s.counts).map(([k, v]) => `tracker_events_total{outcome="${k}"} ${v}\n`).join("") +
          `tracker_queue_depth ${s.inFlight}\ntracker_ingest_lag_p95_ms ${s.slo.p95}\ntracker_error_budget_used ${s.slo.budgetUsed}\n`,
      );
    }
    case "GET /api/state":
      return json(res, 200, await snapshot(pool, pipeline));
    case "GET /api/contracts":
      return json(res, 200, { current: CONTRACT_V1, proposals: PROPOSALS });
    case "POST /api/traffic":
      await inTurn(() => pipeline.sendTraffic());
      return json(res, 202, { sent: true });
    case "POST /api/outage": {
      const seconds = Math.min(10, Math.max(1, Number((await body(req)).seconds) || 6));
      await inTurn(() => {
        pipeline.outage(seconds * 1000);
        return pipeline.sendTraffic();
      });
      return json(res, 202, { seconds });
    }
    case "POST /api/replay":
      if (pipeline.outageLeft()) return json(res, 409, { error: "The database is still failing." });
      return json(res, 202, { replayed: await inTurn(() => pipeline.replay()) });
    case "POST /api/reset":
      await inTurn(() => pipeline.reset());
      return json(res, 200, { reset: true });
    case "POST /api/review": {
      let proposed;
      try {
        proposed = parseContract((await body(req)).contract);
      } catch (error) {
        return json(res, 400, { error: (error as Error).message });
      }
      return json(res, 200, review(proposed, recordedCorpus()));
    }
    default:
      return json(res, 404, { error: "not found" });
  }
}

const server = createServer((req, res) => {
  route(req, res).catch((error) => {
    console.error(error);
    if (!res.headersSent) json(res, 500, { error: "request failed" });
  });
});
server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
process.on("SIGTERM", () => process.exit(0));

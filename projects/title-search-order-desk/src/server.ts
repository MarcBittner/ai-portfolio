import { Client, Connection } from "@temporalio/client";
import { NativeConnection, Worker, type WorkflowBundleOption } from "@temporalio/worker";
import { existsSync, readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { fileURLToPath, pathToFileURL } from "node:url";
import { RECORDER_CONTRACT } from "./adapters/recorder-soap.ts";
import { TAX_CONTRACT } from "./adapters/tax-rest.ts";
import { COURTS_CONTRACT } from "./adapters/courts-graphql.ts";
import { makeActivities } from "./activities.ts";
import { changes, migrate, pool, rows } from "./db.ts";
import { history } from "./history.ts";
import { acceptRecorderCallback, CallbackRefused, decide, openOrder, resetDesk, SCENARIOS } from "./orders.ts";
import { SCHEMAS } from "./schema.ts";
import type { Scenario } from "./types.ts";
import { handleVendor, readBody } from "./vendors.ts";

const TASK_QUEUE = "title-search";
const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript"],
  "/style.css": ["style.css", "text/css"],
};

const SEARCHES: Record<string, object> = {
  judgment: { liens: [{ type: "judgment" }] },
  creditor: { liens: [{ creditor: "Harbor Supply Co" }] },
  mortgage: { instruments: [{ type: "MORTGAGE", party: "Lakeshore Savings Bank" }] },
};

async function search(key: string) {
  const filter = JSON.stringify(SEARCHES[key] ?? SEARCHES.judgment);
  const sql = "SELECT file_no, county, vendor FROM records WHERE doc @> $1::jsonb ORDER BY id DESC";
  const found = await rows(sql, [filter]);
  const plan = await rows<{ "QUERY PLAN": string }>(`EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF) ${sql}`, [filter]);
  const [total] = await rows<{ n: number }>("SELECT count(*)::int AS n FROM records");
  return {
    sql: sql.replace("$1", `'${filter}'`),
    plan: plan.map((r) => r["QUERY PLAN"]),
    matches: found.length,
    of: total!.n,
    first: found.slice(0, 8),
  };
}

async function desk() {
  const [orders, invoices] = await Promise.all([
    rows("SELECT id, data, status, exceptions, due_at FROM orders ORDER BY opened_at DESC"),
    rows("SELECT order_id, amount_cents, status FROM invoices"),
  ]);
  return { orders, invoices };
}

async function detail(client: Client, id: string) {
  const [order] = await rows("SELECT id, data, status, exceptions, due_at FROM orders WHERE id = $1", [id]);
  if (!order) return undefined;
  const [payloads, correlations, events, notices, steps] = await Promise.all([
    rows(
      `SELECT DISTINCT ON (p.vendor) p.vendor, p.sha256, p.body, r.doc
       FROM vendor_payloads p LEFT JOIN records r ON r.payload_id = p.id
       WHERE p.order_id = $1 ORDER BY p.vendor, p.id DESC`,
      [id],
    ),
    rows("SELECT correlation_id, vendor, ticket, status, duplicates FROM correlations WHERE order_id = $1 ORDER BY created_at", [id]),
    rows("SELECT text, to_char(at AT TIME ZONE 'America/New_York', 'HH24:MI:SS') AS at FROM events WHERE order_id = $1 ORDER BY id", [id]),
    rows("SELECT kind, channel, status FROM notifications WHERE order_id = $1 ORDER BY at, channel", [id]),
    history(client, id).catch(() => []),
  ]);
  return { order, payloads, correlations, events, notices, history: steps };
}

function json(res: ServerResponse, code: number, body: unknown): void {
  res.writeHead(code, { "content-type": "application/json", "cache-control": "private, no-store" });
  res.end(JSON.stringify(body));
}

async function workflowBundle(): Promise<{ workflowBundle: WorkflowBundleOption } | { workflowsPath: string }> {
  const built = fileURLToPath(new URL("../workflow-bundle.js", import.meta.url));
  if (existsSync(built)) return { workflowBundle: { codePath: built } };
  return { workflowsPath: fileURLToPath(new URL("./workflows.ts", import.meta.url)) };
}

export async function start(opts: { port: number; temporal: string }) {
  await migrate();
  const self = `http://127.0.0.1:${opts.port}`;
  const connection = await Connection.connect({ address: opts.temporal, connectTimeout: "60s" });
  const client = new Client({ connection });
  const native = await NativeConnection.connect({ address: opts.temporal });
  const worker = await Worker.create({
    connection: native,
    taskQueue: TASK_QUEUE,
    activities: makeActivities(self),
    ...(await workflowBundle()),
    maxCachedWorkflows: 30,
    maxConcurrentActivityTaskExecutions: 8,
    maxConcurrentWorkflowTaskExecutions: 4,
  });
  await resetDesk(client);

  let resetting: Promise<void> | undefined;
  async function api(req: IncomingMessage, res: ServerResponse, url: URL): Promise<void> {
    const path = url.pathname;
    if (path === "/health") {
      await pool.query("SELECT 1");
      await connection.workflowService.getSystemInfo({});
      return json(res, 200, { ok: true, node: process.versions.node, worker: worker.getState() });
    }
    if (path === "/api/desk") return json(res, 200, { ...(await desk()), scenarios: SCENARIOS });
    if (path.startsWith("/api/orders/") && req.method === "GET") {
      const found = await detail(client, path.slice("/api/orders/".length));
      return found ? json(res, 200, found) : json(res, 404, { error: "no such order" });
    }
    if (path === "/api/search") return json(res, 200, await search(url.searchParams.get("q") ?? ""));
    if (path === "/api/contracts") {
      return json(res, 200, { recorder: RECORDER_CONTRACT, tax: TAX_CONTRACT, courts: COURTS_CONTRACT, schemas: SCHEMAS });
    }
    if (path === "/api/stream") {
      res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache, no-transform", "x-accel-buffering": "no" });
      let timer: NodeJS.Timeout | undefined;
      const push = () => void (timer ??= setTimeout(() => ((timer = undefined), res.write("data: change\n\n")), 250));
      changes.on("change", push);
      const beat = setInterval(() => res.write(": beat\n\n"), 20_000);
      res.write("data: change\n\n");
      res.on("close", () => (changes.off("change", push), clearInterval(beat), clearTimeout(timer)));
      return;
    }
    if (req.method !== "POST") return json(res, 404, { error: "not found" });
    if (path === "/callbacks/recorder") {
      const result = await acceptRecorderCallback(client, await readBody(req));
      return json(res, 200, { result });
    }
    const body = JSON.parse((await readBody(req)) || "{}");
    if (path === "/api/orders") {
      if (!Object.hasOwn(SCENARIOS, body.scenario)) return json(res, 422, { error: "unknown scenario" });
      return json(res, 201, { id: await openOrder(client, TASK_QUEUE, body.scenario as Scenario) });
    }
    const decision = /^\/api\/orders\/(ord-\w+)\/decision$/.exec(path);
    if (decision) {
      if (!["clear", "resend", "cancel"].includes(body.action)) return json(res, 422, { error: "unknown action" });
      await decide(client, decision[1]!, body.action, String(body.note ?? ""));
      return json(res, 202, { ok: true });
    }
    if (path === "/api/reset") {
      resetting ??= resetDesk(client).finally(() => (resetting = undefined));
      await resetting;
      return json(res, 200, { ok: true });
    }
    return json(res, 404, { error: "not found" });
  }

  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", self);
      const file = FILES[url.pathname];
      if (file) {
        res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" });
        return void res.end(readFileSync(new URL(`../public/${file[0]}`, import.meta.url)));
      }
      if (await handleVendor(req, res, url, self)) return;
      await api(req, res, url);
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      if (res.headersSent) return void res.end();
      if (err instanceof RangeError || err instanceof CallbackRefused) return json(res, 409, { error: message });
      if (/not found|already completed/i.test(message)) return json(res, 409, { error: "That order's workflow has already finished." });
      console.error(err);
      json(res, 500, { error: "request failed" });
    }
  });
  await new Promise<void>((ok) => server.listen(opts.port, "0.0.0.0", ok));
  const running = worker.run();
  return {
    client,
    async stop() {
      server.closeAllConnections();
      server.close();
      worker.shutdown();
      await running;
      await connection.close();
      await native.close();
    },
    running,
  };
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const app = await start({ port: Number(process.env.PORT ?? 8080), temporal: process.env.TEMPORAL_ADDRESS ?? "127.0.0.1:7233" });
  console.log("title search order desk listening");
  await app.running;
  process.exit(0);
}

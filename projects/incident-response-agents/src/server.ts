import { createServer } from "node:http";
import type { IncomingMessage, ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { AlreadyDecided, Engine, NotFound } from "./engine.ts";
import { runEval } from "./eval.ts";
import * as knowledge from "./knowledge.ts";
import * as llm from "./llm.ts";
import { TASKS } from "./tasks.ts";
import { TOOLS } from "./tools.ts";

const VERSION = "0.2.0";
const engine = new Engine();
const INDEX_HTML = readFileSync(new URL("../public/index.html", import.meta.url));
const evalCache = new Map<string, unknown>();

class HttpError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function send(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 10_000) throw new HttpError(413, "body too large");
    chunks.push(c as Buffer);
  }
  if (!chunks.length) return {};
  try {
    const v = JSON.parse(Buffer.concat(chunks).toString());
    if (typeof v !== "object" || v === null || Array.isArray(v)) throw new Error("not an object");
    return v as Record<string, unknown>;
  } catch {
    throw new HttpError(422, "body must be a JSON object");
  }
}

const visitor = (req: IncomingMessage): string =>
  String(req.headers["x-forwarded-for"] ?? "").split(",")[0].trim() || req.socket.remoteAddress || "";

function snap(id: string) {
  try {
    return engine.snapshot(id);
  } catch (e) {
    if (e instanceof NotFound) throw new HttpError(404, "no such run");
    throw e;
  }
}

async function events(id: string, req: IncomingMessage, res: ServerResponse): Promise<void> {
  snap(id);
  res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", "x-accel-buffering": "no" });
  let open = true;
  req.on("close", () => {
    open = false;
  });
  let last = -1;
  for (let i = 0; i < 1500 && open; i++) {
    const s = engine.snapshot(id);
    if (s.version !== last) {
      last = s.version;
      res.write(`data: ${JSON.stringify(s)}\n\n`);
    } else if (["done", "crashed", "awaiting_approval"].includes(s.status)) break;
    await new Promise((r) => setTimeout(r, 300));
  }
  res.end();
}

async function route(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://x");
  const path = url.pathname;
  const get = req.method === "GET";
  const post = req.method === "POST";
  let m: RegExpMatchArray | null;

  if (get && path === "/health") return send(res, 200, { status: "ok", version: VERSION, gateway: llm.configured() });
  if (get && path === "/") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    return void res.end(INDEX_HTML);
  }
  if (get && path === "/api/catalogue") {
    return send(res, 200, {
      tasks: TASKS.map((t) => ({ id: t.id, title: t.title, ticket: t.ticket })),
      tools: Object.values(TOOLS).map((t) => ({ name: t.name, description: t.description, risky: t.risky, schema: t.schema })),
      services: Object.keys(knowledge.GRAPH).sort(),
      gateway: llm.configured(),
    });
  }
  if (get && path === "/api/search") {
    const q = url.searchParams.get("q") ?? "";
    const service = url.searchParams.get("service");
    const mode = url.searchParams.get("mode") ?? "hybrid";
    if (!["hybrid", "bm25", "vector"].includes(mode)) throw new HttpError(422, "mode must be hybrid, bm25 or vector");
    if (!q.trim() || q.length > 200) throw new HttpError(422, "q must be 1 to 200 characters");
    if (service && !(service in knowledge.GRAPH)) throw new HttpError(422, "unknown service");
    const hits = knowledge.INDEX.search(q, service || null, 3, mode as knowledge.Mode);
    return send(res, 200, { query: q, mode, hits, blast_radius: service ? knowledge.blastRadius(service) : [] });
  }
  if (post && path === "/api/runs") {
    const b = await readJson(req);
    if ([...engine.runs.values()].filter((r) => r.active).length >= 3) throw new HttpError(429, "three runs are already active; wait a moment");
    const crash = b.crash_after ?? null;
    if (crash !== null && !(Number.isInteger(crash) && (crash as number) >= 1 && (crash as number) <= 20)) {
      throw new HttpError(422, "crash_after must be 1 to 20");
    }
    if (b.tasks !== undefined && !(Array.isArray(b.tasks) && b.tasks.every((t) => typeof t === "string"))) {
      throw new HttpError(422, "tasks must be a list of ids");
    }
    try {
      const run = engine.start({
        policy: typeof b.policy === "string" ? b.policy : "strict",
        useLlm: b.use_llm === undefined ? true : Boolean(b.use_llm),
        crashAfter: crash as number | null,
        visitor: visitor(req),
        tasks: b.tasks as string[] | undefined,
      });
      return send(res, 200, { id: run.id });
    } catch (e) {
      if (e instanceof RangeError) throw new HttpError(422, e.message);
      throw e;
    }
  }
  if (get && path === "/api/eval") {
    const policy = url.searchParams.get("policy") ?? "strict";
    if (policy !== "strict" && policy !== "lax") throw new HttpError(422, "policy must be strict or lax");
    if (!evalCache.has(policy)) evalCache.set(policy, await runEval(policy));
    return send(res, 200, evalCache.get(policy));
  }
  if ((m = path.match(/^\/api\/runs\/([0-9a-f]+)(\/[a-z]+)?$/))) {
    const id = m[1];
    const sub = m[2] ?? "";
    if (get && sub === "") return send(res, 200, snap(id));
    if (get && sub === "/trace") {
      snap(id);
      return send(res, 200, { calls: engine.trace(id, url.searchParams.get("task")) });
    }
    if (get && sub === "/events") return events(id, req, res);
    if (post && sub === "/decide") {
      const b = await readJson(req);
      if (!Number.isInteger(b.call_id) || typeof b.approve !== "boolean") throw new HttpError(422, "call_id and approve are required");
      try {
        await engine.decide(id, b.call_id as number, b.approve);
      } catch (e) {
        if (e instanceof NotFound) throw new HttpError(404, "no such run or call");
        if (e instanceof AlreadyDecided) throw new HttpError(409, e.message);
        throw e;
      }
      return send(res, 200, snap(id));
    }
    if (post && sub === "/resume") {
      try {
        engine.resume(id);
      } catch (e) {
        if (e instanceof NotFound) throw new HttpError(404, "no such run");
        if (e instanceof AlreadyDecided) throw new HttpError(409, e.message);
        throw e;
      }
      return send(res, 200, { id });
    }
  }
  throw new HttpError(404, "not found");
}

export const server = createServer((req, res) => {
  route(req, res).catch((e: unknown) => {
    const status = e instanceof HttpError ? e.status : 500;
    if (res.headersSent) return void res.end();
    send(res, status, { detail: status === 500 ? "internal error" : (e as Error).message });
  });
});

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  server.listen(port, "0.0.0.0", () => console.log(`incident-response-agents on :${port}`));
}

import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import type { DatabaseSync } from "node:sqlite";
import { ACTIONS, reverseEtl, type Role } from "./actions.js";
import { decide, Denied, draftPipeline, investigate, narrate, newRun, type Run } from "./agent.js";
import { runEvals } from "./evals.js";
import type { Model } from "./model.js";
import { downstream } from "./observe.js";
import { ASSETS, createWarehouse, EDGES, PII_COLUMNS, SCENARIOS, type Scenario } from "./warehouse.js";

type Session = { db: DatabaseSync; runs: Map<string, Run> };
const MAX_SESSIONS = 40;
const FILES: Record<string, [string, string]> = { "/": ["index.html", "text/html"], "/app.js": ["app.js", "text/javascript"], "/style.css": ["style.css", "text/css"] };

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const c of req) {
    raw += c;
    if (raw.length > 4000) throw new RangeError("body too large");
  }
  const v: unknown = JSON.parse(raw || "{}");
  return v && typeof v === "object" ? (v as Record<string, unknown>) : {};
}

// A job can outlive its session, whose database is then closed.
function fail(run: Run, e: unknown) {
  run.trace.push({ name: "job", kind: "action", ms: 0, ok: false, detail: e instanceof Error ? e.message : "failed" });
  run.pending = false;
  run.narrative.state = "unavailable";
}

export function createApp(model: Model, publicDir: URL) {
  const sessions = new Map<string, Session>();
  const open = (db: DatabaseSync, id: string, run: Run) => {
    const s = { db, runs: new Map([[run.id, run]]) };
    sessions.delete(id);
    sessions.set(id, s);
    while (sessions.size > MAX_SESSIONS) {
      const [old, v] = sessions.entries().next().value!;
      v.db.close();
      sessions.delete(old);
    }
    return s;
  };

  const send = (res: ServerResponse, status: number, data: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(data));
  };

  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://x");
      const path = url.pathname;
      if (req.method === "GET" && path === "/health") return send(res, 200, { status: "ok" });
      if (req.method === "GET" && FILES[path]) {
        const [file, type] = FILES[path];
        res.writeHead(200, { "content-type": `${type}; charset=utf-8` });
        return res.end(await readFile(new URL(file, publicDir)));
      }
      if (req.method === "GET" && path === "/api/catalog")
        return send(res, 200, { assets: ASSETS, edges: EDGES, piiColumns: PII_COLUMNS, scenarios: SCENARIOS, actions: ACTIONS });
      if (req.method === "GET" && path === "/api/evals") return send(res, 200, await runEvals());
      if (req.method === "GET" && path.startsWith("/api/impact/")) {
        const name = path.slice("/api/impact/".length);
        if (!ASSETS.some((a) => a.name === name)) return send(res, 404, { error: "unknown asset" });
        const db = createWarehouse("healthy");
        const hit = downstream(db, name);
        db.close();
        return send(res, 200, hit);
      }

      const sid = String(req.headers["x-session"] ?? "");
      if (path.startsWith("/api/") && !/^[\w-]{8,64}$/.test(sid)) return send(res, 400, { error: "x-session header required" });

      if (req.method === "POST" && path === "/api/incidents") {
        const b = await body(req);
        const scenario = String(b.scenario) as Scenario;
        if (!Object.hasOwn(SCENARIOS, scenario)) return send(res, 400, { error: "unknown scenario" });
        const db = createWarehouse(scenario);
        const run = newRun("incident", SCENARIOS[scenario].alert);
        open(db, sid, run);
        const job = investigate(db, scenario, b.modelPlan === true ? model : null, run).then((r) => narrate(r, model));
        job.catch((e) => fail(run, e));
        return send(res, 201, run);
      }
      if (req.method === "POST" && path === "/api/pipelines") {
        const request = String((await body(req)).request ?? "").trim().slice(0, 300);
        if (!request) return send(res, 400, { error: "describe the table you want" });
        const db = createWarehouse("healthy");
        const run = newRun("pipeline", request);
        open(db, sid, run);
        draftPipeline(db, request, model, run).catch((e) => fail(run, e));
        return send(res, 201, run);
      }
      const m = /^\/api\/runs\/([\w-]+)(\/decisions|\/sync)?$/.exec(path);
      if (m) {
        const s = sessions.get(sid);
        const run = s?.runs.get(m[1]!);
        if (!s || !run) return send(res, 404, { error: "run not found, start again" });
        if (req.method === "GET" && !m[2]) return send(res, 200, run);
        if (req.method === "POST" && m[2] === "/decisions") {
          const b = await body(req);
          const role = (["viewer", "operator", "admin"] as Role[]).find((r) => r === b.role) ?? "viewer";
          try {
            decide(s.db, run, String(b.proposalId), role, b.approve === true);
          } catch (e) {
            if (e instanceof Denied) return send(res, 403, { error: e.message, run });
            throw e;
          }
          return send(res, 200, run);
        }
        if (req.method === "POST" && m[2] === "/sync") return send(res, 200, { written: reverseEtl(s.db) });
      }
      return send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof SyntaxError || e instanceof RangeError) return send(res, 400, { error: "bad request" });
      console.error(e);
      return send(res, 500, { error: "server error" });
    }
  });
}

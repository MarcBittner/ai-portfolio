import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import { milestones } from "./data.js";
import { forecast } from "./forecast.js";
import { facts, gateway, writeNote } from "./note.js";
import { PlanError, checkPlan, smallestCut, valueLost } from "./plan.js";
import { claims, metrics } from "./review.js";
import type { Milestone, Plan } from "./types.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

/** Each visitor's plan travels with the request. The server keeps none, so visitors and restarts cannot change it. */
function readPlan(m: Milestone, body: Record<string, unknown>): Plan {
  const { changes = [], platformSlipped = false } = body;
  if (!Array.isArray(changes) || changes.length > 20 || !changes.every((c) => typeof c === "string") || typeof platformSlipped !== "boolean") {
    throw new PlanError(422, "Send { changes: [item ids], platformSlipped: true or false }.");
  }
  if (platformSlipped && !m.platform) throw new PlanError(409, "This milestone has no Platform dependency.");
  checkPlan(m, changes);
  return { changes: [...new Set<string>(changes)], platformSlipped };
}

const row = (m: Milestone, plan: Plan) => ({
  id: m.id, team: m.team, name: m.name, date: m.date, reported: m.reported,
  ...forecast(m, plan), asReported: forecast(m, { ...plan, changes: [] }), metrics: metrics(m), ...plan,
});
const detail = (m: Milestone, plan: Plan) => ({
  ...row(m, plan),
  platform: m.platform,
  items: m.items,
  claims: claims(m, plan.platformSlipped),
  valueLost: valueLost(m, plan.changes),
  value: m.items.reduce((s, i) => s + i.value, 0),
  records: { tickets: m.tickets, deploys: m.deploys, bugs: m.bugs, sprints: m.sprints },
});
export type Row = ReturnType<typeof row>;
export type Detail = ReturnType<typeof detail> & { tried?: number };

async function api(req: IncomingMessage, path: string): Promise<[number, unknown]> {
  if (req.method !== "POST") return [404, { error: "Not found" }];
  if (path === "/api/review") {
    const { plans = {} } = await json(req);
    if (!isObject(plans) || Object.entries(plans).some(([id, p]) => !isObject(p) || !milestones.some((m) => m.id === id))) {
      throw new PlanError(422, "Send { plans: { milestone id: plan } }.");
    }
    return [200, { rows: milestones.map((m) => row(m, readPlan(m, (plans[m.id] ?? {}) as Record<string, unknown>))) }];
  }
  const [, id, action] = path.match(/^\/api\/milestones\/([a-z]+)(?:\/(cut|note))?$/) ?? [];
  const m = milestones.find((x) => x.id === id);
  if (!m) return [404, { error: "Not found" }];
  const plan = readPlan(m, await json(req));
  if (action === "cut") {
    const cut = smallestCut(m, plan);
    if (!cut) throw new PlanError(409, "No allowed cut makes this date. Move the date or bring in capacity.");
    return [200, { ...detail(m, { ...plan, changes: cut.changes }), tried: cut.tried }];
  }
  if (action === "note") {
    const base = process.env.LLM_GATEWAY_URL;
    return [200, await writeNote(facts(m, plan), base ? gateway(base) : undefined)];
  }
  return [200, detail(m, plan)];
}

export function createApp(webDir: string): Server {
  const root = resolve(webDir);
  async function file(path: string, res: ServerResponse) {
    const target = join(root, extname(path) ? path : "index.html");
    try {
      if (!target.startsWith(root + sep)) throw new Error("outside");
      const body = await readFile(target);
      res.writeHead(200, { "content-type": TYPES[extname(target)] ?? "application/octet-stream" }).end(body);
    } catch {
      send(res, 404, { error: "Not found" });
    }
  }

  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    try {
      if (path === "/health") return send(res, 200, { status: "ok" });
      if (path.startsWith("/api/")) return send(res, ...(await api(req, path)));
      await file(path, res);
    } catch (error) {
      if (error instanceof PlanError) return send(res, error.status, { error: error.message });
      console.error(error);
      send(res, 500, { error: "Something went wrong." });
    }
  });
}

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

async function json(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  // Read to the end even when it is too long: stopping early would cut the connection before the answer.
  for await (const chunk of req) if (text.length <= 4000) text += chunk;
  if (text.length > 4000) throw new PlanError(422, "Request too large.");
  try {
    const value = JSON.parse(text);
    if (isObject(value)) return value;
  } catch { /* falls through to the refusal below */ }
  throw new PlanError(422, "Send a JSON object.");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const web = new URL("../web", import.meta.url).pathname;
  const server = createApp(web).listen(Number(process.env.PORT || 8080), "0.0.0.0");
  // Node runs as process 1 in the container, where an unhandled SIGTERM is ignored.
  process.on("SIGTERM", () => { server.close(() => process.exit(0)); server.closeAllConnections(); });
}

import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { extname, join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import { AS_OF, milestones } from "./data.js";
import { forecast } from "./forecast.js";
import { facts, gateway, writeNote } from "./note.js";
import { PlanError, checkPlan, smallestCut, valueLost } from "./plan.js";
import { claims, metrics } from "./review.js";
import type { Milestone, Plan } from "./types.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

export function createApp(webDir: string): Server {
  let plans = new Map<string, Plan>();
  const planOf = (id: string): Plan => plans.get(id) ?? { changes: [], platformSlipped: false };

  const row = (m: Milestone) => ({
    id: m.id, team: m.team, name: m.name, date: m.date, reported: m.reported,
    ...forecast(m, planOf(m.id)), metrics: metrics(m), changes: planOf(m.id).changes,
  });
  const detail = (m: Milestone) => ({
    ...row(m),
    platformSlipped: planOf(m.id).platformSlipped,
    platform: m.platform,
    items: m.items,
    claims: claims(m, planOf(m.id)),
    valueLost: valueLost(m, planOf(m.id).changes),
    value: m.items.reduce((s, i) => s + i.value, 0),
  });

  async function api(req: IncomingMessage, path: string): Promise<[number, unknown]> {
    if (req.method === "GET" && path === "/api/review") return [200, { asOf: AS_OF, rows: milestones.map(row) }];
    if (req.method === "POST" && path === "/api/reset") {
      plans = new Map();
      return [200, { ok: true }];
    }
    const [, id, action] = path.match(/^\/api\/milestones\/([a-z]+)(?:\/([a-z-]+))?$/) ?? [];
    const m = milestones.find((x) => x.id === id);
    if (!m) return [404, { error: "Not found" }];
    if (req.method === "GET" && !action) return [200, detail(m)];
    if (req.method !== "POST") return [404, { error: "Not found" }];
    if (action === "plan") {
      const { changes } = await json(req);
      if (!Array.isArray(changes) || changes.length > 20 || !changes.every((c) => typeof c === "string")) {
        throw new PlanError(422, "Send { changes: [item ids] }.");
      }
      checkPlan(m, changes);
      plans.set(m.id, { ...planOf(m.id), changes: [...new Set<string>(changes)] });
      return [200, detail(m)];
    }
    if (action === "cut") {
      const cut = smallestCut(m, planOf(m.id));
      if (!cut) throw new PlanError(409, "No allowed cut lands this date. Move the date or add people.");
      plans.set(m.id, { ...planOf(m.id), changes: cut.changes });
      return [200, { ...detail(m), tried: cut.tried }];
    }
    if (action === "platform-slip") {
      if (!m.platform) throw new PlanError(409, "This milestone has no Platform dependency.");
      plans.set(m.id, { ...planOf(m.id), platformSlipped: true });
      return [200, detail(m)];
    }
    if (action === "note") {
      const base = process.env.LLM_GATEWAY_URL;
      return [200, await writeNote(facts(m, planOf(m.id)), base ? gateway(base) : undefined)];
    }
    return [404, { error: "Not found" }];
  }

  const root = resolve(webDir);
  async function file(path: string, res: ServerResponse) {
    const target = join(root, path === "/" ? "index.html" : path);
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

async function json(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4000) throw new PlanError(422, "Request too large.");
  }
  try {
    const value = JSON.parse(text);
    if (value && typeof value === "object") return value;
  } catch { /* falls through to the refusal below */ }
  throw new PlanError(422, "Send a JSON object.");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const web = new URL("../web", import.meta.url).pathname;
  createApp(web).listen(Number(process.env.PORT || 8080), "0.0.0.0");
}

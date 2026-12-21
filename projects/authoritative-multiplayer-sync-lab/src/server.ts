import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { DEFAULTS, runSync, type SyncParams } from "./sync.js";
import { bench, fleetYaml, place, type FleetSpec } from "./fleet.js";
import { FLEET_PRESETS, SYNC_PRESETS } from "./presets.js";

class BadRequest extends Error {}
const page = readFileSync("public/index.html", "utf8");

async function json(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new BadRequest("request too large");
  }
  try {
    const d = JSON.parse(raw || "{}");
    if (d && typeof d === "object") return d;
  } catch {}
  throw new BadRequest("request body must be JSON");
}

const num = (v: unknown, lo: number, hi: number, name: string) => {
  const n = Number(v);
  if (!Number.isFinite(n) || n < lo || n > hi) throw new BadRequest(`${name} must be between ${lo} and ${hi}`);
  return n;
};

function syncParams(b: any): SyncParams {
  const base = { ...DEFAULTS, ...(typeof b.preset === "string" && Object.hasOwn(SYNC_PRESETS, b.preset) ? SYNC_PRESETS[b.preset].params : {}) };
  const p: SyncParams = { ...base };
  if (b.latencyMs !== undefined) p.latencyMs = num(b.latencyMs, 0, 600, "latencyMs");
  if (b.jitterMs !== undefined) p.jitterMs = num(b.jitterMs, 0, 200, "jitterMs");
  if (b.lossPct !== undefined) p.lossPct = num(b.lossPct, 0, 30, "lossPct");
  if (b.tickHz !== undefined) p.tickHz = num(b.tickHz, 10, 60, "tickHz");
  if (b.players !== undefined) p.players = num(b.players, 2, 200, "players");
  if (b.cheater !== undefined) p.cheater = Boolean(b.cheater);
  if (b.validate !== undefined) p.validate = Boolean(b.validate);
  if (b.dropAt !== undefined) p.dropAt = num(b.dropAt, -1, p.ticks, "dropAt");
  if (b.dropTicks !== undefined) p.dropTicks = num(b.dropTicks, 0, 200, "dropTicks");
  if (b.graceTicks !== undefined) p.graceTicks = num(b.graceTicks, 1, 400, "graceTicks");
  if (b.seed !== undefined) p.seed = num(b.seed, 0, 1e6, "seed");
  return p;
}

function fleetSpec(b: any): FleetSpec {
  const spec: FleetSpec = structuredClone(
    typeof b.preset === "string" && Object.hasOwn(FLEET_PRESETS, b.preset) ? FLEET_PRESETS[b.preset].spec : FLEET_PRESETS.alpha.spec,
  );
  if (b.drain !== undefined) {
    if (b.drain !== "" && !spec.servers.some((s) => s.id === b.drain)) throw new BadRequest("unknown server to drain");
    spec.drain = b.drain || undefined;
  }
  return spec;
}

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const url = req.url?.split("?")[0] ?? "/";
    if (req.method === "GET") {
      if (url === "/health") return send(200, { ok: true });
      if (url === "/") return send(200, page, "text/html; charset=utf-8");
      if (url === "/api/presets")
        return send(200, {
          sync: Object.entries(SYNC_PRESETS).map(([id, v]) => ({ id, title: v.title, note: v.note })),
          fleet: Object.entries(FLEET_PRESETS).map(([id, v]) => ({ id, title: v.title, spec: v.spec })),
        });
      return send(404, { error: "not found" });
    }
    if (req.method !== "POST") return send(405, { error: "method not allowed" });
    const b = await json(req);
    if (url === "/api/sync") return send(200, runSync(syncParams(b)));
    if (url === "/api/fleet") {
      const spec = fleetSpec(b);
      return send(200, { spec, ...place(spec), yaml: fleetYaml(spec) });
    }
    if (url === "/api/bench") {
      const hz = b.tickHz === undefined ? 20 : num(b.tickHz, 10, 60, "tickHz");
      return send(200, { rows: bench([100, 400, 1000, 2000], hz) });
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof BadRequest) return send(400, { error: e.message });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));

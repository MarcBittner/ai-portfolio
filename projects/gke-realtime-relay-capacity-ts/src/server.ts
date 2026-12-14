import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { exporterSource, manifests, nodePool } from "./emit.js";
import { buildPlan, type Spec } from "./model.js";
import { SAMPLES } from "./samples.js";
import { spike } from "./sim.js";

class BadRequest extends Error {}
const page = readFileSync("public/index.html", "utf8");

async function json(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new BadRequest("request too large");
  }
  try {
    const data = JSON.parse(raw || "{}");
    if (data && typeof data === "object") return data;
  } catch {}
  throw new BadRequest("request body must be JSON");
}

const num = (v: unknown, lo: number, hi: number, name: string) => {
  const n = Number(v);
  if (!Number.isFinite(n) || n < lo || n > hi) throw new BadRequest(`${name} must be between ${lo} and ${hi}`);
  return n;
};

function applyEdits(base: Spec, b: any): Spec {
  const s: Spec = structuredClone(base);
  if (b.p99BudgetMs !== undefined) s.p99BudgetMs = num(b.p99BudgetMs, 40, 500, "p99BudgetMs");
  if (b.drainSec !== undefined) s.drainSec = num(b.drainSec, 5, 3600, "drainSec");
  if (b.rampPerSec !== undefined) s.rampPerSec = num(b.rampPerSec, 1, 20000, "rampPerSec");
  if (b.podStartSec !== undefined) s.podStartSec = num(b.podStartSec, 5, 300, "podStartSec");
  if (b.surviveRegionLoss !== undefined) s.surviveRegionLoss = Boolean(b.surviveRegionLoss);
  return s;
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
      if (url === "/api/samples") return send(200, { samples: Object.entries(SAMPLES).map(([id, s]) => ({ id, title: s.title, spec: s })) });
      return send(404, { error: "not found" });
    }
    if (req.method !== "POST") return send(405, { error: "method not allowed" });
    const b = await json(req);
    if (url === "/api/plan") {
      if (typeof b.sample !== "string" || !Object.hasOwn(SAMPLES, b.sample)) throw new BadRequest("unknown sample");
      const spec = applyEdits(SAMPLES[b.sample], b);
      const plan = buildPlan(spec);
      const first = plan.regions[0];
      const surge = b.surgeSec === undefined ? 120 : num(b.surgeSec, 15, 300, "surgeSec");
      return send(200, {
        spec, ...plan, blocked: plan.gates.filter((g) => !g.ok).map((g) => g.id),
        files: Object.fromEntries([...plan.regions.map((r) => [`${r.region}/relay.yaml`, manifests(r, spec)]), [`${first.region}/node-pool.sh`, nodePool(first)], ["relay/metrics.ts", exporterSource]]),
        spike: Object.fromEntries(plan.regions.map((r) => [r.region, spike(r, spec, surge)])),
      });
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof BadRequest) return send(400, { error: e.message });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));

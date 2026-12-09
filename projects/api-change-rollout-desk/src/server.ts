import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { agentTools } from "./agent-tools.ts";
import { runEval } from "./eval.ts";
import { chat } from "./gateway.ts";
import { checkNotice, facts, SYSTEM, templateNotice } from "./notice.ts";
import { review } from "./review.ts";
import { canary, REGIONS } from "./rollout.ts";
import { BASE, CONSUMERS, SAMPLES } from "./samples.ts";
import type { Json } from "./types.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));
const teams = CONSUMERS.map((c) => c.team);
const audit: Json[] = [];

function record(entry: Json) {
  const prev = audit.at(-1)?.hash ?? "genesis";
  const body = { at: new Date().toISOString(), ...entry, prev };
  const saved = { ...body, hash: createHash("sha256").update(JSON.stringify(body)).digest("hex").slice(0, 16) };
  audit.push(saved);
  if (audit.length > 200) audit.shift();
  return saved;
}

class BadRequest extends Error {}

async function readBody(req: IncomingMessage): Promise<Json> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 60_000) throw new BadRequest("request too large");
  }
  try {
    const v = JSON.parse(raw || "{}");
    if (v && typeof v === "object") return v;
  } catch {}
  throw new BadRequest("body is not a JSON object");
}

function reviewed(input: Json) {
  const spec = input.spec;
  if (!spec || typeof spec !== "object" || !spec.paths) throw new BadRequest("spec must be an OpenAPI object with paths");
  return { spec, result: review(BASE, spec, String(input.description ?? ""), CONSUMERS) };
}

async function api(req: IncomingMessage, path: string): Promise<Json> {
  if (req.method === "GET") {
    if (path === "/health") return { ok: true };
    if (path === "/api/samples") return { base: BASE, consumers: CONSUMERS, samples: SAMPLES, regions: REGIONS };
    if (path === "/api/eval") return runEval();
  }
  if (req.method === "POST") {
    const input = await readBody(req);
    if (path === "/api/review") return reviewed(input).result;
    if (path === "/api/notice") {
      const { result } = reviewed(input);
      // The author's description never reaches the model, so text planted there cannot steer the notice.
      const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
      const reply = await chat(SYSTEM, facts(result), visitor, 240);
      if (!reply || reply.tier === "offline")
        return { source: "template", text: templateNotice(result), label: "The shared free model did not answer (it may be busy); this is the built-in template.", problems: [] };
      const problems = checkNotice(reply.text, result, teams);
      return problems.length
        ? { source: "template", text: templateNotice(result), draft: reply.text, label: `Model draft rejected (${reply.label || reply.tier}); showing the template.`, problems }
        : { source: "model", text: reply.text, label: reply.label || reply.tier, problems };
    }
    if (path === "/api/approve") {
      const { spec, result } = reviewed(input);
      const approver = String(input.approver ?? "").trim().slice(0, 60);
      if (!approver) throw new BadRequest("a named approver is required");
      if (result.verdict === "blocked") return { approved: false, reason: "The gate is closed: fix the blocking findings first.", audit: record({ approver, decision: "refused", verdict: result.verdict }) };
      const tools = agentTools(spec);
      return {
        approved: true,
        mode: result.verdict === "ship" ? "publish" : "publish beside the old version",
        routes: tools.map((t) => ({ route: t.route, scopes: t.requiredScopes })),
        audit: record({ approver, decision: "approved", verdict: result.verdict }),
      };
    }
    if (path === "/api/canary") {
      const bad = REGIONS.includes(String(input.badRegion)) ? { [String(input.badRegion)]: 0.021 } : {};
      return { stages: canary(bad) };
    }
    if (path === "/api/agent-tools") {
      const { spec, result } = reviewed(input);
      return result.verdict === "blocked" ? { tools: [], reason: "No tools are generated from a blocked spec." } : { tools: agentTools(spec) };
    }
  }
  return { error: "not found", status: 404 };
}

function send(res: ServerResponse, status: number, type: string, body: string | Buffer) {
  res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
  res.end(body);
}

export const server = createServer(async (req, res) => {
  const path = new URL(req.url ?? "/", "http://x").pathname;
  if (req.method === "GET" && path === "/") return send(res, 200, "text/html; charset=utf-8", page);
  try {
    const out = await api(req, path);
    send(res, out.status ?? 200, "application/json", JSON.stringify(out));
  } catch (e) {
    const bad = e instanceof BadRequest || e instanceof TypeError;
    send(res, bad ? 400 : 500, "application/json", JSON.stringify({ error: bad ? (e as Error).message : "internal error" }));
  }
});

if (process.argv[1]?.endsWith("server.ts")) server.listen(Number(process.env.PORT ?? 8000), "0.0.0.0");

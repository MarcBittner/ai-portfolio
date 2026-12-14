import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { ChangeError, Store, verifyChain } from "./audit.js";
import * as burn from "./burn.js";
import { runEval } from "./evalset.js";
import { asDict, merge, modelJson, MAX_TOKENS, SYSTEM } from "./intent.js";
import { gatewayChat } from "./llm.js";
import { write } from "./note.js";
import { plan } from "./plan.js";
import { SAMPLES } from "./samples.js";

class BadRequest extends Error {}

const page = readFileSync("public/index.html", "utf8");
const store = new Store();
const SESSION = /^[A-Za-z0-9_-]{8,64}$/;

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

const session = (b: any) => {
  if (typeof b.session !== "string" || !SESSION.test(b.session)) throw new BadRequest("session must be 8 to 64 letters, digits, - or _");
  return store.get(b.session);
};

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const url = req.url?.split("?")[0] ?? "/";
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim() || "anon";
    if (req.method === "GET") {
      if (url === "/health") return send(200, { ok: true });
      if (url === "/") return send(200, page, "text/html; charset=utf-8");
      if (url === "/api/samples")
        return send(200, {
          samples: Object.entries(SAMPLES).map(([id, [title, request]]) => ({ id, title, request })),
          scenarios: Object.entries(burn.SCENARIOS).map(([id, s]) => ({ id, service: s.service, title: s.title })),
        });
      if (url === "/api/eval") return send(200, runEval());
      return send(404, { error: "not found" });
    }
    if (req.method !== "POST") return send(405, { error: "method not allowed" });

    const b = await json(req);
    if (url === "/api/plan") {
      const text = String(b.request ?? "");
      if (text.length < 10 || text.length > 600) throw new BadRequest("request must be 10 to 600 characters");
      const s = session(b);
      const reply = await gatewayChat(SYSTEM, text, visitor, MAX_TOKENS);
      const proposed = modelJson(reply.text);
      const label = reply.text && !Object.keys(proposed).length ? `${reply.label}: reply was not usable JSON, parser used` : reply.label;
      const { intent, source, rejected } = merge(text, proposed);
      const p = plan(intent, text);
      const change = s.propose(intent.service, p.gates);
      return send(200, { intent: asDict(intent), source, rejected, model: { tier: reply.tier, label }, gates: p.gates, estimate: p.estimate,
        review: p.review, files: p.files, change, audit: s.log, chain_ok: verifyChain(s.log) });
    }
    const m = url.match(/^\/api\/changes\/([\w-]+)\/(approve|apply)$/);
    if (m) {
      const s = session(b);
      const approver = String(b.approver ?? "reviewer").slice(0, 40) || "reviewer";
      try {
        const change = m[2] === "approve" ? s.approve(m[1], approver) : s.apply(m[1]);
        return send(200, { change, audit: s.log, chain_ok: verifyChain(s.log) });
      } catch (e) {
        if (e instanceof ChangeError) return send(409, { error: e.message });
        throw e;
      }
    }
    if (url === "/api/alerts") {
      if (typeof b.scenario !== "string" || !Object.hasOwn(burn.SCENARIOS, b.scenario)) return send(404, { error: "unknown scenario" });
      const slo = Number(b.slo ?? 99.9);
      if (!(slo >= 99 && slo <= 99.99)) throw new BadRequest("slo must be between 99 and 99.99");
      const result = burn.run(b.scenario, slo);
      return send(200, { ...result, note: await write(result, gatewayChat, visitor) });
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof BadRequest) return send(400, { error: e.message });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));

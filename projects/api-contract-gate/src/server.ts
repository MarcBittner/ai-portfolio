import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { CONSUMERS } from "./consumers.js";
import { runEval } from "./evalset.js";
import { runGate } from "./gate.js";
import { gatewayChat } from "./llm.js";
import { notice, repair } from "./repair.js";
import { SpecError } from "./spec.js";

const read = (p: string) => readFileSync(p, "utf8");
const base = read("samples/base.yaml");
const samples = [
  { id: "rename-and-require", title: "Rename a field, require another", note: "A plausible cleanup that breaks two teams." },
  { id: "safe-addition", title: "Additive change", note: "New optional field and parameter. Should pass." },
  { id: "remove-endpoint", title: "Remove an endpoint, tighten a scope", note: "No deprecation window." },
].map((s) => ({ ...s, spec: read(`samples/${s.id}.yaml`) }));
const page = read("public/index.html");
const evaluation = runEval(base);
const teams = CONSUMERS.map((c) => c.team);

async function body(req: IncomingMessage): Promise<{ head: string }> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 100_000) throw new SpecError("request too large");
  }
  let data: any;
  try {
    data = JSON.parse(raw);
  } catch {
    throw new SpecError("request body must be JSON");
  }
  if (typeof data?.head !== "string") throw new SpecError("`head` (the proposed spec) is required");
  return { head: data.head };
}

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const route = `${req.method} ${req.url?.split("?")[0]}`;
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
    if (route === "GET /health") return send(200, { ok: true });
    if (route === "GET /") return send(200, page, "text/html; charset=utf-8");
    if (route === "GET /api/samples") return send(200, { base, samples, consumers: CONSUMERS, eval: evaluation });
    if (route === "POST /api/check") return send(200, runGate(base, (await body(req)).head));
    if (route === "POST /api/repair") {
      const { head } = await body(req);
      return send(200, await repair(base, head, gatewayChat, visitor));
    }
    if (route === "POST /api/notice") {
      const { head } = await body(req);
      return send(200, await notice(runGate(base, head), teams, gatewayChat, visitor));
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof SpecError) return send(400, { error: e.message });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));

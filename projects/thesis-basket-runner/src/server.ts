import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { evaluate } from "./eval.ts";
import { gatewayLlm } from "./llm.ts";
import { mcp } from "./mcp.ts";
import { approve, createTake, naiveComparison, Refused, resume, runOrders, view, weekdayCheck, type Take } from "./takes.ts";

const MAX_TAKES = 500;
const page = readFileSync(new URL("../public/index.html", import.meta.url));

export function makeServer(llm = gatewayLlm(process.env.LLM_GATEWAY_URL)) {
  const takes = new Map<string, Take>();
  const evalReport = evaluate();
  const keep = () => { while (takes.size > MAX_TAKES) takes.delete(takes.keys().next().value!); };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const body = async (req: IncomingMessage) => {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4000) throw new Refused(413, "request too large");
    }
    try { return JSON.parse(raw || "{}") ?? {}; } catch { throw new Refused(400, "bad JSON"); }
  };

  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0]!.trim();
    try {
      if (req.method === "GET") {
        if (path === "/health") return send(res, 200, { ok: true });
        if (path === "/") {
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          return res.end(page);
        }
        if (path === "/api/eval") return send(res, 200, await evalReport);
      }
      if (req.method === "POST") {
        const b = await body(req);
        if (path === "/mcp") {
          const out = await mcp(b, takes, llm, visitor);
          keep();
          return send(res, 200, out);
        }
        if (path === "/api/takes") {
          const t = await createTake(String(b.text ?? ""), llm, visitor);
          takes.set(t.id, t);
          keep();
          return send(res, 200, view(t));
        }
        const m = path.match(/^\/api\/takes\/([a-f0-9]+)\/(approve|run|resume|check|naive)$/);
        if (m) {
          const t = takes.get(m[1]!);
          if (!t) throw new Refused(404, "This take expired. Start it again.");
          if (m[2] === "approve") approve(t, String(b.hash));
          else if (m[2] === "run") runOrders(t, String(b.scenario));
          else if (m[2] === "resume") resume(t);
          else if (m[2] === "check") await weekdayCheck(t, llm, visitor);
          else return send(res, 200, naiveComparison(t, String(b.scenario)));
          return send(res, 200, view(t));
        }
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "internal error" });
    }
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  makeServer().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

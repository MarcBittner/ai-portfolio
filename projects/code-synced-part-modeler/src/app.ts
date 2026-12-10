import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { SYSTEM, planByRules, planFromModel } from "./planner";
import { applyEdit } from "./codemod";
import { evaluate } from "./evals";
import { gatewayChat, type Chat } from "./model";

const MAX_BODY = 16_000;

export function createApp(chat: Chat = gatewayChat, publicDir = join(__dirname, "..", "public")) {
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > MAX_BODY) throw new Error("request too large");
    }
    return JSON.parse(data || "{}") ?? {};
  };
  const files: Record<string, [string, string]> = {
    "/": ["index.html", "text/html; charset=utf-8"],
    "/app.js": ["app.js", "text/javascript"],
    "/worker.js": ["worker.js", "text/javascript"],
  };

  async function plan(request: string, source: string, live: boolean, visitor: string) {
    let by = "rules", note: string | undefined;
    let proposal = planByRules(request, source);
    if (live) {
      try {
        const answer = await chat(SYSTEM, `Code:\n${source}\nRequest: ${request}`, visitor);
        if (answer.tier === "offline") note = "Only the offline placeholder answered, so the rules planner was used.";
        else {
          proposal = planFromModel(answer.text, request, source);
          by = `model (${answer.label || answer.tier})`;
        }
      } catch (e) {
        note = `${(e as Error).message}, so the rules planner was used.`;
      }
    }
    if (!proposal.ok) return { ok: false, by, note, reason: proposal.reason };
    const result = applyEdit(source, proposal.edit);
    return result.ok ? { ok: true, by, note, edit: proposal.edit, summary: result.summary, change: result.change } : { ok: false, by, note, reason: result.reason };
  }

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/api/eval") return send(res, 200, evaluate());
      if (req.method === "POST" && url.pathname === "/api/plan") {
        const { request, source, live } = await readJson(req);
        if (typeof request !== "string" || !request.trim() || request.length > 300 || typeof source !== "string" || source.length > 4000)
          return send(res, 400, { error: "Send a request of up to 300 characters and a program of up to 4000." });
        const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0];
        return send(res, 200, await plan(request.trim(), source, live === true, visitor));
      }
      const file = req.method === "GET" ? files[url.pathname] : undefined;
      if (file) {
        res.writeHead(200, { "content-type": file[1] });
        return res.end(readFileSync(join(publicDir, file[0])));
      }
      send(res, 404, { error: "not found" });
    } catch {
      send(res, 400, { error: "bad request" });
    }
  });
}

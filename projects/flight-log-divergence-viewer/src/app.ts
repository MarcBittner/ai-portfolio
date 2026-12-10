import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AXES, DETECTORS, analyze, type Detector } from "./analyze";
import { gate } from "./evals";
import { parseLog } from "./log";
import { SYSTEM, checkNote, facts, gatewayChat, type Chat } from "./model";
import { SCENARIOS, simulate, toJsonl, type Scenario } from "./sim";

const MAX_BODY = 800_000;

export function createApp(chat: Chat = gatewayChat, publicDir = join(__dirname, "..", "public")) {
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > MAX_BODY) throw new Error("too large");
    }
    return JSON.parse(data || "{}") ?? {};
  };
  const asDetector = (v: unknown): Detector => (typeof v === "string" && Object.hasOwn(DETECTORS, v) ? (v as Detector) : "sustained");
  const files: Record<string, [string, string]> = { "/": ["index.html", "text/html"], "/app.js": ["app.js", "text/javascript"] };

  async function debrief(source: string, visitor: string) {
    const result = analyze(parseLog(source));
    if (!result.first) return { by: "rules", note: result.summary, why: "Nothing diverged, so the model was not asked to explain anything." };
    const relevant = [...result.before, result.events.find((e) => e.id === "D1")!];
    try {
      const answer = await chat(SYSTEM, facts(relevant), visitor);
      if (answer.tier === "offline") return { by: "rules", note: result.summary, why: "Only the offline placeholder answered." };
      const rejected = checkNote(answer.text, relevant);
      return rejected.length
        ? { by: "rules", note: result.summary, why: `The model note was rejected: it ${rejected.join("; ")}.`, rejected: answer.text }
        : { by: "model", note: answer.text, why: `Passed the citation and number check. ${answer.label}` };
    } catch (e) {
      return { by: "rules", note: result.summary, why: `No model note: ${(e as Error).message}.` };
    }
  }

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    try {
      if (req.method === "GET" && url.pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && url.pathname === "/api/config") return send(res, 200, { scenarios: SCENARIOS, axes: AXES, detectors: DETECTORS });
      if (req.method === "GET" && url.pathname === "/api/sample") {
        const name = url.searchParams.get("scenario") ?? "";
        if (!Object.hasOwn(SCENARIOS, name)) return send(res, 404, { error: "no such flight" });
        return send(res, 200, { log: toJsonl(simulate(name as Scenario)) });
      }
      if (req.method === "GET" && url.pathname === "/api/scorecard") return send(res, 200, gate(asDetector(url.searchParams.get("detector"))));
      if (req.method === "POST" && (url.pathname === "/api/analyze" || url.pathname === "/api/debrief")) {
        const body = await readJson(req);
        if (typeof body.log !== "string" || !body.log.trim()) return send(res, 400, { error: "Send a log: one JSON object per line." });
        if (url.pathname === "/api/debrief") {
          const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0];
          return send(res, 200, await debrief(body.log, visitor));
        }
        const log = parseLog(body.log);
        return send(res, 200, { ...analyze(log, asDetector(body.detector)), telemetry: log.telemetry, problems: log.problems.slice(0, 20) });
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

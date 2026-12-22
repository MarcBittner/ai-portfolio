import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage } from "node:http";
import { extname, join, normalize } from "node:path";
import { analyse, decisionRecord, DEFAULT_PLAN, extractionOrder, parsePlan } from "./boundaries.js";
import { createCutover } from "./cutover.js";
import { MODULES, OPERATIONS } from "./monolith.js";
import { createTriage, type FailureMode, type Model } from "./triage.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20000) throw new Error("body too large");
  }
  const parsed: unknown = raw ? JSON.parse(raw) : {};
  return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
}

export function createApp(model: Model, webDir: string) {
  let cutover = createCutover();
  const triage = createTriage(model);

  const api = async (route: string, input: Record<string, unknown>): Promise<unknown> => {
    switch (route) {
      case "GET /api/monolith":
        return { modules: MODULES, operations: OPERATIONS, defaultPlan: DEFAULT_PLAN, order: extractionOrder() };
      case "POST /api/boundaries": {
        const plan = parsePlan(input.plan);
        return { problems: analyse(plan), record: decisionRecord(plan) };
      }
      case "GET /api/cutover":
        return cutover.state();
      case "POST /api/cutover": {
        let message = "";
        if (input.action === "settings") {
          cutover.faults.serviceDown = input.serviceDown === true;
          cutover.faults.deliverTwice = input.deliverTwice === true;
          cutover.faults.publish = input.publish === "direct" ? "direct" : "outbox";
        } else if (input.action === "file") {
          cutover.fileBugs();
          message = "Filed 10 bug reports in the monolith.";
        } else if (input.action === "relay") message = cutover.relay();
        else if (input.action === "switch") message = cutover.switchReads().message;
        else if (input.action === "reset") {
          cutover = createCutover();
          message = "Started over.";
        }
        return { ...cutover.state(), message };
      }
      case "POST /api/triage": {
        const mode = ["timeout", "garbage", "down"].includes(input.mode as string) ? (input.mode as FailureMode) : "none";
        return triage.run(String(input.report ?? ""), mode);
      }
      case "POST /api/triage/reset":
        triage.reset();
        return { breaker: "closed" };
      default:
        return undefined;
    }
  };

  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const json = (status: number, value: unknown) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(value));
    };
    try {
      if (path === "/health") return json(200, { ok: true });
      if (path.startsWith("/api/")) {
        const out = await api(`${req.method} ${path}`, req.method === "POST" ? await body(req) : {});
        return out === undefined ? json(404, { error: "not found" }) : json(200, out);
      }
      const file = path === "/" ? "index.html" : normalize(path).replace(/^\/+/, "");
      const content = await readFile(join(webDir, file));
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(content);
    } catch (error) {
      const missing = (error as NodeJS.ErrnoException).code === "ENOENT";
      json(missing ? 404 : 400, { error: missing ? "not found" : "bad request" });
    }
  });
}

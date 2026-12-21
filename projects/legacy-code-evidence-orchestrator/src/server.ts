import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import type { IncomingMessage, Server, ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { buildModel } from "./model.ts";
import type { CodeModel } from "./model.ts";
import { ApprovalError, PATTERNS, decideApproval, runQuestion } from "./orchestrator.ts";
import type { RunResult } from "./orchestrator.ts";
import { runEval } from "./eval.ts";
import { SAMPLES } from "./samples.ts";
import { TOOLS } from "./tools.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const MAX_BODY = 16_384;
const MAX_QUESTION = 500;
const MAX_RUNS = 100;

const TITLE = "Legacy codebase evidence orchestrator";
const TAGLINE =
  "Ask a question about a legacy benefits-claims codebase in plain English. A planner picks a reusable workflow, a retrieval agent ranks evidence, a tracer calls structured code tools, and a verifier rejects any claim the cited line does not support.";

class BadRequest extends Error {
  status: number;
  constructor(message: string, status = 400) {
    super(message);
    this.status = status;
  }
}

async function readBody(req: IncomingMessage): Promise<string> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > MAX_BODY) throw new BadRequest("request body too large", 413);
    chunks.push(c);
  }
  return Buffer.concat(chunks).toString("utf8");
}

export interface App {
  handle: (req: IncomingMessage, res: ServerResponse) => Promise<void>;
  model: CodeModel;
  runs: Map<string, RunResult>;
  evalCache: Map<string, Awaited<ReturnType<typeof runEval>>>;
}

export function createApp(model: CodeModel = buildModel()): App {
  const runs = new Map<string, RunResult>();
  const evalCache = new Map<string, Awaited<ReturnType<typeof runEval>>>();

  const keepRun = (run: RunResult) => {
    runs.set(run.runId, run);
    while (runs.size > MAX_RUNS) {
      const oldest = runs.keys().next().value as string;
      runs.delete(oldest);
    }
  };

  const json = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json; charset=utf-8", "x-content-type-options": "nosniff", "cache-control": "no-store" });
    res.end(JSON.stringify(body));
  };

  const visitorOf = (req: IncomingMessage): string => {
    const fwd = req.headers["x-forwarded-for"];
    const first = (Array.isArray(fwd) ? fwd[0] : fwd ?? "").split(",")[0].trim();
    return first || req.socket.remoteAddress || "";
  };

  const handle = async (req: IncomingMessage, res: ServerResponse): Promise<void> => {
    const url = new URL(req.url ?? "/", "http://localhost");
    const path = url.pathname;
    try {
      if (req.method === "GET" && path === "/health") {
        return json(res, 200, { status: "ok", llm_gateway: Boolean(process.env.LLM_GATEWAY_URL) });
      }
      if (req.method === "GET" && (path === "/" || path === "/index.html")) {
        const body = await readFile(new URL("index.html", PUBLIC));
        res.writeHead(200, { "content-type": "text/html; charset=utf-8", "x-content-type-options": "nosniff" });
        res.end(body);
        return;
      }
      if (req.method === "GET" && path === "/api/meta") {
        return json(res, 200, {
          title: TITLE,
          tagline: TAGLINE,
          samples: SAMPLES,
          patterns: PATTERNS,
          tools: TOOLS,
          corpus: {
            files: model.files.size,
            lines: [...model.files.values()].reduce((n, l) => n + l.length, 0),
            chunks: model.chunks.length,
            methods: model.symbols.filter((s) => s.kind === "method").length,
            procedureRules: model.procedureRules.length,
            feeRows: model.fees.length,
          },
          llm_gateway: Boolean(process.env.LLM_GATEWAY_URL),
        });
      }
      if (req.method === "GET" && path === "/api/patterns") {
        return json(res, 200, { patterns: PATTERNS });
      }
      if (req.method === "GET" && path === "/api/eval") {
        const mode = url.searchParams.get("mode") === "degraded" ? "stale-index" : null;
        const key = mode ?? "normal";
        let report = evalCache.get(key);
        if (!report) {
          report = mode ? await runEval({ degraded: mode }) : await runEval({ model });
          evalCache.set(key, report);
        }
        return json(res, 200, report);
      }
      if (req.method === "POST" && path === "/api/ask") {
        const body = JSON.parse((await readBody(req)) || "{}") as { question?: unknown };
        const question = typeof body.question === "string" ? body.question.trim() : "";
        if (!question) throw new BadRequest("a question is required");
        if (question.length > MAX_QUESTION) throw new BadRequest(`question is longer than ${MAX_QUESTION} characters`);
        const run = await runQuestion(question, { model, visitor: visitorOf(req) });
        keepRun(run);
        return json(res, 200, run);
      }
      if (req.method === "POST" && path === "/api/approve") {
        const body = JSON.parse((await readBody(req)) || "{}") as { runId?: unknown; approver?: unknown; decision?: unknown };
        const run = typeof body.runId === "string" ? runs.get(body.runId) : undefined;
        if (!run) throw new BadRequest("run not found", 404);
        const approver = typeof body.approver === "string" ? body.approver : "";
        const decision = body.decision === "reject" ? "reject" : "approve";
        try {
          const approval = decideApproval(run, approver, decision);
          return json(res, 200, { runId: run.runId, approval, audit: run.audit });
        } catch (e) {
          if (e instanceof ApprovalError) throw new BadRequest(e.message);
          throw e;
        }
      }
      return json(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof BadRequest) return json(res, e.status, { error: e.message });
      if (e instanceof SyntaxError) return json(res, 400, { error: "invalid JSON body" });
      console.error(e);
      return json(res, 500, { error: "internal error" });
    }
  };

  return { handle, model, runs, evalCache };
}

export function startServer(app: App, port: number): Promise<Server> {
  const server = createServer((req, res) => {
    void app.handle(req, res);
  });
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "0.0.0.0", () => resolve(server));
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const app = createApp();
  const port = Number(process.env.PORT ?? 8080);
  startServer(app, port).then(() => {
    console.log(`legacy-code-evidence-orchestrator listening on ${port}`);
  });
}

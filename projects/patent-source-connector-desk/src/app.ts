import { createServer, IncomingMessage, Server, ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { ask, connect } from "./agent.js";
import { checkDraft } from "./check.js";
import { evaluate } from "./evaluate.js";
import { mcpServer } from "./mcp.js";
import { coverage, Fault, FAULTS } from "./register.js";
import { REGISTER } from "./data.js";
import { SKILL, Stage, STAGES } from "./tools.js";

const PUBLIC = fileURLToPath(new URL("../../public", import.meta.url));
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

class HttpError extends Error { constructor(public status: number, message: string) { super(message); } }

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4000) throw new HttpError(413, "request too large");
  }
  try {
    const v = JSON.parse(raw || "{}");
    if (v && typeof v === "object") return v;
  } catch { /* falls through */ }
  throw new HttpError(400, "send a JSON object");
}

const stageOf = (v: unknown): Stage => {
  const s = STAGES.find((x) => x === Number(v));
  if (!s) throw new HttpError(400, "stage must be 1, 2 or 3");
  return s;
};
const faultOf = (v: unknown): Fault => {
  const f = FAULTS.find((x) => x === (v ?? "none"));
  if (!f) throw new HttpError(400, `fault must be one of ${FAULTS.join(", ")}`);
  return f;
};
const textOf = (v: unknown, field: string, max: number): string => {
  const t = typeof v === "string" ? v.trim() : "";
  if (!t) throw new HttpError(400, `${field} is empty`);
  if (t.length > max) throw new HttpError(400, `${field} is longer than ${max} characters`);
  return t;
};

const send = (res: ServerResponse, status: number, data: unknown) => {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(data));
};

async function api(path: string, b: Record<string, unknown>): Promise<unknown> {
  if (path === "/api/ask") return ask(textOf(b.question, "question", 200), stageOf(b.stage), faultOf(b.fault));
  if (path === "/api/check") return { sentences: checkDraft(textOf(b.draft, "draft", 1000)) };
  if (path === "/api/evaluate") {
    const stage = stageOf(b.stage);
    return { v1: await evaluate(stage, "v1"), v2: await evaluate(stage, "v2") };
  }
  if (path === "/api/tools") {
    const { client, close } = await connect(stageOf(b.stage), "none");
    try {
      const { tools } = await client.listTools();
      return { tools: tools.map((t) => ({ name: t.name, description: t.description })), skill: SKILL };
    } finally {
      await close();
    }
  }
  throw new HttpError(404, "not found");
}

export function createApp(): Server {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://x");
      const path = url.pathname;
      if (path === "/health") return send(res, 200, { status: "ok" });

      if (path === "/mcp") {
        if (req.method !== "POST") throw new HttpError(405, "POST only");
        const mcp = mcpServer(stageOf(url.searchParams.get("stage") ?? 3));
        const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
        res.on("close", () => { void transport.close(); void mcp.close(); });
        await mcp.connect(transport);
        return await transport.handleRequest(req, res, await body(req));
      }

      if (path === "/api/source" && req.method === "GET") return send(res, 200, { ...coverage(), sample: REGISTER["DM-1001"] });
      if (path.startsWith("/api/")) {
        if (req.method !== "POST") throw new HttpError(404, "not found");
        return send(res, 200, await api(path, await body(req)));
      }

      if (req.method !== "GET") throw new HttpError(404, "not found");
      const file = path === "/" ? "index.html" : path.slice(1);
      if (!/^(index\.html|app\.css|build\/app\.js)$/.test(file)) throw new HttpError(404, "not found");
      res.writeHead(200, { "content-type": TYPES[extname(file)], "cache-control": "no-cache" });
      res.end(await readFile(join(PUBLIC, file)));
    } catch (e) {
      const status = e instanceof HttpError ? e.status : 500;
      if (status === 500) console.error(e);
      if (!res.headersSent) send(res, status, { error: e instanceof HttpError ? e.message : "internal error" });
    }
  });
}

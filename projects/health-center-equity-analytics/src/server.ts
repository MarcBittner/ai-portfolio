import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { PATIENTS } from "./data";
import { EVAL_SET, SAMPLES } from "./evalset";
import { runEval } from "./evalrun";
import { configured } from "./llm";
import { ask } from "./pipeline";
import { MEASURES, MIN_CELL } from "./measures";

const PUBLIC = join(__dirname, "..", "..", "public");
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

function send(res: ServerResponse, status: number, body: unknown, type = "application/json") {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(type === "application/json" ? JSON.stringify(body) : (body as string));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 5_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  return chunks.length ? JSON.parse(Buffer.concat(chunks).toString()) : {};
}

export async function handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://x");
  const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim();
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true });
    if (url.pathname === "/api/config")
      return send(res, 200, { model: configured(), samples: SAMPLES, patients: PATIENTS.length, minCell: MIN_CELL, measures: Object.fromEntries(Object.entries(MEASURES).map(([k, v]) => [k, v.label])) });
    if (url.pathname === "/api/ask" && req.method === "POST") {
      const b = await readJson(req);
      if (typeof b.question !== "string" || !b.question.trim()) return send(res, 400, { error: "question is required" });
      return send(res, 200, await ask(b.question, { useModel: b.useModel === true, visitor }));
    }
    if (url.pathname === "/api/eval") return send(res, 200, { ...runEval(), cases: EVAL_SET.length });
    const rel = url.pathname === "/" ? "/index.html" : url.pathname;
    const file = normalize(join(PUBLIC, rel));
    if (file.startsWith(PUBLIC) && existsSync(file) && TYPES[extname(file)]) return send(res, 200, readFileSync(file, "utf8"), TYPES[extname(file)]);
    return send(res, 404, { error: "not found" });
  } catch (e) {
    return send(res, 500, { error: e instanceof Error ? e.message : "error" });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

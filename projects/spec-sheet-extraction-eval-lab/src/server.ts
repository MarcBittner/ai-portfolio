import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { DOCS } from "./docs";
import { gate, runEval } from "./evalrun";
import { Version, VERSIONS } from "./extract";
import { configured } from "./llm";
import { analyze } from "./pipeline";
import { FEED_A, FEED_B, GOLD_PAIRS, resolve, resolveMetrics } from "./resolve";
import { Doc } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

const isVersion = (v: unknown): v is Version => typeof v === "string" && v in VERSIONS;

function send(res: ServerResponse, status: number, body: unknown, type = "application/json") {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(type === "application/json" ? JSON.stringify(body) : (body as string));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 20_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  return chunks.length ? JSON.parse(Buffer.concat(chunks).toString()) : {};
}

export async function handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://x");
  const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0].trim();
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true });
    if (url.pathname === "/api/config") return send(res, 200, { model: configured(), versions: VERSIONS });
    if (url.pathname === "/api/docs") return send(res, 200, DOCS.map(({ id, title, kind, text, gold }) => ({ id, title, kind, text, gold })));
    if (url.pathname === "/api/extract" && req.method === "POST") {
      const b = await readJson(req);
      const version = isVersion(b.version) ? b.version : "v2";
      let doc: Doc | undefined = DOCS.find((d) => d.id === b.docId);
      if (!doc && typeof b.text === "string" && b.text.trim()) doc = { id: "custom", title: "Pasted text", kind: "reagent", text: b.text.slice(0, 4000), gold: {} };
      if (!doc) return send(res, 400, { error: "unknown document" });
      const a = await analyze(doc, { version, useModel: b.useModel === true, simulateBad: b.simulateBad === true, visitor });
      return send(res, 200, { ...a, gold: doc.gold, text: doc.text });
    }
    if (url.pathname === "/api/eval") {
      const v = url.searchParams.get("version");
      return send(res, 200, runEval(isVersion(v) ? v : "v2"));
    }
    if (url.pathname === "/api/gate") {
      const b = url.searchParams.get("baseline");
      const c = url.searchParams.get("candidate");
      return send(res, 200, gate(isVersion(b) ? b : "v2", isVersion(c) ? c : "v3"));
    }
    if (url.pathname === "/api/resolve") {
      const candidates = resolve();
      return send(res, 200, { feedA: FEED_A, feedB: FEED_B, gold: GOLD_PAIRS, candidates, metrics: resolveMetrics(candidates) });
    }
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

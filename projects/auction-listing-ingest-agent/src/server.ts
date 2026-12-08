import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { join, extname } from "node:path";
import { FEEDS, FEED_LABEL } from "./data";
import { runEval, EvalReport } from "./eval";
import { gatewayAsk } from "./llm";
import { Pipeline } from "./pipeline";
import { scenarios } from "./scenarios";
import { FeedId } from "./types";

const PUBLIC = join(__dirname, "..", "..", "public");
const sessions = new Map<string, Pipeline>();
let evalCache: EvalReport | null = null;

function session(req: IncomingMessage): Pipeline {
  const id = String(req.headers["x-session"] ?? "anon").slice(0, 40);
  const now = Date.now();
  for (const [k, p] of sessions) if (now - p.touched > 30 * 60_000) sessions.delete(k);
  if (sessions.size > 200 && !sessions.has(id)) sessions.delete(sessions.keys().next().value as string);
  let p = sessions.get(id);
  if (!p) { p = new Pipeline(); sessions.set(id, p); }
  p.touched = now;
  return p;
}

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 200_000) throw new Error("body too large"); }
  return s ? (JSON.parse(s) as Record<string, unknown>) : {};
}

const visitor = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "anon").split(",")[0].trim();
const isFeed = (v: unknown): v is FeedId => FEEDS.includes(v as FeedId);

export async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  try {
    if (url.pathname === "/health") return send(res, 200, { ok: true, name: "auction-listing-ingest-agent" });
    if (url.pathname.startsWith("/api/")) {
      const p = session(req);
      if (url.pathname === "/api/state" && req.method === "GET") {
        return send(res, 200, {
          feeds: p.summary().map((f) => ({ ...f, label: FEED_LABEL[f.feed] })),
          scenarios: scenarios().map(({ id, feed, title, story }) => ({ id, feed, title, story })),
          catalog: p.catalog(), audit: p.audit, llm: Boolean(process.env.LLM_GATEWAY_URL),
        });
      }
      if (url.pathname === "/api/reset" && req.method === "POST") {
        sessions.delete(String(req.headers["x-session"] ?? "anon").slice(0, 40));
        return send(res, 200, { ok: true });
      }
      if (url.pathname === "/api/receive" && req.method === "POST") {
        const b = await readBody(req);
        const sc = scenarios().find((s) => s.id === b.scenario);
        if (!sc) return send(res, 400, { error: "unknown scenario" });
        return send(res, 200, { scenario: sc.id, preview: sc.text.slice(0, 700), report: p.ingest(sc.feed, sc.text) });
      }
      if (url.pathname === "/api/heal" && req.method === "POST") {
        const b = await readBody(req);
        if (!isFeed(b.feed)) return send(res, 400, { error: "unknown feed" });
        const ask = b.useModel === false ? undefined : gatewayAsk(visitor(req));
        return send(res, 200, await p.heal(b.feed, ask));
      }
      if (url.pathname === "/api/decide" && req.method === "POST") {
        const b = await readBody(req);
        return send(res, 200, p.decide(String(b.id), b.approve === true));
      }
      if (url.pathname === "/api/eval" && req.method === "GET") {
        evalCache ??= await runEval();
        return send(res, 200, evalCache);
      }
      return send(res, 404, { error: "not found" });
    }
    const file = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const path = join(PUBLIC, file);
    if (!path.startsWith(PUBLIC) || !existsSync(path)) { res.writeHead(404); return res.end("not found"); }
    const types: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
    res.writeHead(200, { "content-type": `${types[extname(path)] ?? "text/plain"}; charset=utf-8` });
    res.end(readFileSync(path));
  } catch (e) {
    send(res, 400, { error: e instanceof Error ? e.message : String(e) });
  }
}

if (require.main === module) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { deadLetters, feedHealth, ingest, openDb, queue } from "./db.js";
import { SOURCES } from "./feeds.js";
import { gatewayChat } from "./llm.js";
import { reviewerNote } from "./note.js";
import { BATCH } from "./scenario.js";
import { capacity, checkManifests, loadManifests } from "./platform.js";

const page = readFileSync("public/index.html", "utf8");
const manifests = loadManifests();
let db = await openDb();

async function json(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 100_000) throw new Error("request too large");
  }
  return raw ? JSON.parse(raw) : {};
}

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const url = new URL(req.url ?? "/", "http://x");
    const route = `${req.method} ${url.pathname}`;
    const visitor = String(req.headers["x-forwarded-for"] ?? req.socket.remoteAddress ?? "").split(",")[0];
    if (route === "GET /health") return send(200, { ok: true });
    if (route === "GET /") return send(200, page, "text/html; charset=utf-8");
    if (route === "GET /api/batch") return send(200, BATCH.map(({ source, label, note }) => ({ source, label, note })));
    if (route === "POST /api/deliver") {
      const { index } = await json(req);
      const d = BATCH[index];
      if (!d) return send(400, { error: "no such delivery" });
      return send(200, await ingest(db, d.source, d.raw));
    }
    if (route === "POST /api/ingest") {
      const { source, raw } = await json(req);
      if (!SOURCES.includes(source) || typeof raw !== "string") return send(400, { error: "source must be feed-a, feed-b or feed-c, and raw a string" });
      return send(200, await ingest(db, source, raw));
    }
    if (route === "GET /api/raw") return send(200, { raw: BATCH[Number(url.searchParams.get("i"))]?.raw ?? "" });
    if (route === "GET /api/state") return send(200, { queue: await queue(db), dead: await deadLetters(db), health: await feedHealth(db) });
    if (route === "POST /api/reset") {
      const old = db;
      db = await openDb();
      setTimeout(() => old.close().catch(console.error), 5000); // calls already running still use the old one
      return send(200, { ok: true });
    }
    if (route === "POST /api/note") {
      const { id } = await json(req);
      const row = (await queue(db)).find((r: any) => r.id === id) as any;
      if (!row) return send(404, { error: "no such application" });
      return send(200, await reviewerNote(gatewayChat, visitor, row.applicant, row.verdict, row.flags));
    }
    if (route === "GET /api/platform") {
      const rate = Math.min(2000, Math.max(0, Number(url.searchParams.get("rate") ?? 20)));
      return send(200, { checks: checkManifests(manifests), capacity: capacity(manifests, rate), yaml: readFileSync("k8s/platform.yaml", "utf8") });
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof SyntaxError) return send(400, { error: "body must be JSON" });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));

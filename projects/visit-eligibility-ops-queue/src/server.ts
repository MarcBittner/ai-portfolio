import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { PrismaClient } from "@prisma/client";
import { runEval } from "./evalset.js";
import { readNote } from "./llm.js";
import { decide, DECISIONS, enqueue, startWorkers, type Decision } from "./queue.js";

const db = new PrismaClient();
const page = readFileSync(new URL("../public/index.html", import.meta.url));

const send = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4096) throw new Error("body too large");
  }
  const parsed: unknown = JSON.parse(raw || "{}");
  return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
}

async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  if (req.method === "GET" && url.pathname === "/") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    return res.end(page);
  }
  if (url.pathname === "/health") {
    await db.$queryRaw`SELECT 1`;
    return send(res, 200, { ok: true });
  }
  if (url.pathname === "/api/eval") return send(res, 200, runEval());

  // Each browser gets its own batch id, so visitors never see or change each other's queue.
  const batch = String(req.headers["x-batch"] ?? "");
  if (!/^[a-z0-9]{8,32}$/.test(batch)) return send(res, 400, { error: "missing batch id" });

  if (req.method === "POST" && url.pathname === "/api/batch") {
    await db.check.deleteMany({ where: { createdAt: { lt: new Date(Date.now() - 3_600_000) } } });
    if ((await db.check.count()) > 3000) return send(res, 429, { error: "The demo is busy. Try again in a few minutes." });
    return send(res, 200, await enqueue(db, batch));
  }
  if (req.method === "GET" && url.pathname === "/api/checks") {
    const checks = await db.check.findMany({
      where: { batch },
      orderBy: { visitAt: "asc" },
      include: { events: { orderBy: { id: "asc" } } },
    });
    return send(res, 200, { checks });
  }
  const m = url.pathname.match(/^\/api\/checks\/(\d{1,9})\/(decision|read-note)$/);
  if (req.method === "POST" && m) {
    const id = Number(m[1]);
    if (m[2] === "decision") {
      const body = await readJson(req);
      const decision = String(body.decision);
      if (!Object.hasOwn(DECISIONS, decision)) return send(res, 400, { error: "unknown decision" });
      const result = await decide(db, batch, id, decision as Decision, String(body.note ?? "").slice(0, 300));
      return send(res, result.ok ? 200 : 409, result);
    }
    const check = await db.check.findFirst({ where: { id, batch } });
    const note = (check?.response as { note?: string } | null)?.note;
    if (!note) return send(res, 404, { error: "no payer note on this check" });
    return send(res, 200, await readNote(note, batch));
  }
  return send(res, 404, { error: "not found" });
}

createServer((req, res) => {
  handle(req, res).catch((err) => {
    console.error(err);
    if (!res.headersSent) send(res, 500, { error: "server error" });
  });
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0", () => console.log("listening"));

startWorkers(db);

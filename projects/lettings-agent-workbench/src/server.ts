import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { PROPERTIES } from "./data.ts";
import { openDb, type Db } from "./db.ts";
import { execute, review } from "./engine.ts";
import { evaluate, feedbackCases } from "./evals.ts";
import { gatewayChat, type Chat } from "./reader.ts";
import { PAGE } from "./ui.ts";
import { VERSIONS, WORKFLOWS } from "./workflows.ts";

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 4_000) throw new Error("body too large");
    chunks.push(c as Buffer);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") as Record<string, unknown>;
}

function send(res: ServerResponse, status: number, data: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store" });
  res.end(typeof data === "string" ? data : JSON.stringify(data));
}

const text = (v: unknown, max: number) => (typeof v === "string" ? v.slice(0, max).trim() : "");

export function makeServer(db: Db, chat: Chat = gatewayChat) {
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    const route = `${req.method} ${url.pathname}`;
    try {
      if (route === "GET /health") return send(res, 200, { ok: true, database: db.kind });
      if (route === "GET /") return send(res, 200, PAGE, "text/html; charset=utf-8");
      if (route === "GET /api/meta")
        return send(res, 200, {
          database: db.kind, properties: PROPERTIES, versions: VERSIONS,
          workflows: WORKFLOWS.map(({ id, title, samples, outcomes }) => ({ id, title, samples, outcomes })),
        });
      if (route === "GET /api/queue")
        return send(res, 200, await db.query("select id, workflow, property, message, reason, decision from runs where status = 'needs_human' order by id desc limit 10"));
      if (route === "GET /api/outbox")
        return send(res, 200, await db.query("select run_id, tool, payload from outbox order by run_id desc limit 10"));
      if (route === "POST /api/run") {
        const b = await body(req);
        const message = text(b.message, 400);
        if (!message) return send(res, 400, { error: "message required" });
        await db.query("delete from runs where id <= (select coalesce(max(id), 0) - 200 from runs)");
        return send(res, 200, await execute(db,
          { workflow: text(b.workflow, 40), version: text(b.version, 40) || "v1", property: text(b.property, 10), message },
          b.live === true ? chat : undefined));
      }
      if (route === "POST /api/review") {
        const b = await body(req);
        return send(res, 200, await review(db, Number(b.id) | 0, { approve: b.approve === true, correct: text(b.correct, 40) || undefined }));
      }
      if (route === "GET /api/eval")
        return send(res, 200, await evaluate(url.searchParams.get("version") ?? "v1", await feedbackCases(db)));
      send(res, 404, { error: "not found" });
    } catch (e) {
      send(res, 400, { error: e instanceof Error ? e.message : "bad request" });
    }
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  makeServer(await openDb()).listen(port, () => console.log(`listening on ${port}`));
}

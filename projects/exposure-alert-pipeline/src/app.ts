import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { authenticate, canIngest, DEMO_TOKENS, type Principal } from "./auth.ts";
import { openDb } from "./db.ts";
import { IdempotencyConflict, makeNotifier, Pipeline, ValidationError, type Clock } from "./pipeline.ts";
import { PAGE } from "./ui.ts";

function send(res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}): void {
  const isStr = typeof body === "string";
  res.writeHead(status, { "content-type": isStr ? "text/html; charset=utf-8" : "application/json", "cache-control": "no-store", ...headers });
  res.end(isStr ? body : JSON.stringify(body));
}

async function readJson(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 16_384) throw new ValidationError("body too large");
    chunks.push(c as Buffer);
  }
  if (!chunks.length) return {};
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    throw new ValidationError("body is not valid JSON");
  }
}

export function buildApp(clock: Clock = Date.now, dbPath = ":memory:"): { server: Server; pipeline: Pipeline } {
  const notifier = makeNotifier();
  const pipeline = new Pipeline(openDb(dbPath), clock, notifier);

  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://x");
      const path = url.pathname;
      if (req.method === "GET" && path === "/health") return send(res, 200, { ok: true });
      if (req.method === "GET" && path === "/") return send(res, 200, PAGE.replace("__TOKENS__", JSON.stringify(Object.keys(DEMO_TOKENS))));

      const who: Principal | null = authenticate(req.headers.authorization);
      if (!who) return send(res, 401, { error: "missing or unknown bearer token" });
      const analystOnly = (): boolean => {
        if (who.role === "analyst") return true;
        send(res, 403, { error: "analyst role required" });
        return false;
      };

      if (req.method === "POST" && path === "/api/events") {
        const key = String(req.headers["idempotency-key"] ?? "");
        if (!key) return send(res, 400, { error: "Idempotency-Key header is required" });
        const body = (await readJson(req)) as { memberId?: string };
        if (!canIngest(who, String(body.memberId))) return send(res, 403, { error: "a member can only report on their own account" });
        const r = pipeline.ingest(key, body);
        return send(res, r.replay ? 200 : 202, { id: r.id, status: "accepted", replay: r.replay }, r.replay ? { "idempotent-replay": "true" } : {});
      }
      if (req.method === "GET" && path === "/api/cases") {
        return send(res, 200, pipeline.cases(who.role === "member" ? who.memberId : undefined));
      }
      if (req.method === "GET" && path === "/api/events") {
        if (!analystOnly()) return;
        return send(res, 200, pipeline.events());
      }
      if (req.method === "GET" && path === "/api/metrics") {
        if (!analystOnly()) return;
        return send(res, 200, pipeline.metrics());
      }
      if (req.method === "GET" && path === "/api/audit") {
        if (!analystOnly()) return;
        return send(res, 200, pipeline.audit());
      }
      if (req.method === "POST" && path === "/api/faults") {
        if (!analystOnly()) return;
        const b = (await readJson(req)) as { failNext?: number };
        pipeline.notifier.failuresRemaining = Math.max(0, Math.min(20, Number(b.failNext) || 0));
        return send(res, 200, { failuresRemaining: pipeline.notifier.failuresRemaining });
      }
      const rp = /^\/api\/dlq\/(\d+)\/replay$/.exec(path);
      if (req.method === "POST" && rp) {
        if (!analystOnly()) return;
        return pipeline.replay(Number(rp[1]), who.actor) ? send(res, 200, { replayed: true }) : send(res, 409, { error: "event is not in the dead-letter queue" });
      }
      return send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof ValidationError) return send(res, 422, { error: e.message });
      if (e instanceof IdempotencyConflict) return send(res, 422, { error: e.message });
      return send(res, 500, { error: "internal error" });
    }
  });
  return { server, pipeline };
}

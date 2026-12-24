import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import type pg from "pg";
import { connect, seed } from "./db.ts";
import { Problem, board, fixName, history, remind, retry, retryStep, review, runDue, setPayments, sign } from "./workflow.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript; charset=utf-8"],
};

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

async function json(req: IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > 4096) throw new Problem(413, "Request body over 4 KB");
    chunks.push(c);
  }
  try {
    const v = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
    if (v && typeof v === "object" && !Array.isArray(v)) return v;
  } catch {}
  throw new Problem(400, "Body must be a JSON object");
}

const text = (v: unknown) => (typeof v === "string" ? v : "");

export function createApp(pool: pg.Pool): Server {
  return createServer(async (req, res) => {
    try {
      const path = new URL(req.url ?? "/", "http://x").pathname;
      const route = `${req.method} ${path}`;
      const file = FILES[path];
      if (req.method === "GET" && file) {
        const body = await readFile(new URL(file[0], PUBLIC));
        res.writeHead(200, { "content-type": file[1] });
        return res.end(body);
      }
      if (route === "GET /health") {
        await pool.query("select 1");
        return send(res, 200, { status: "ok" });
      }
      if (route === "GET /api/board") return send(res, 200, await board(pool));
      const one = /^\/api\/experts\/(\d{1,6})(?:\/([a-z-]+))?$/.exec(path);
      if (one) {
        const id = Number(one[1]);
        if (req.method === "GET" && !one[2]) return send(res, 200, await history(pool, id));
        if (req.method === "POST") {
          const b = await json(req);
          const v = Number(b.version);
          if (one[2] === "retry") await retry(pool, id, v);
          else if (one[2] === "fix-name") await fixName(pool, id, v, text(b.legalName));
          else if (one[2] === "review") await review(pool, id, v, text(b.decision), text(b.note));
          else if (one[2] === "sign") await sign(pool, id, v);
          else if (one[2] === "remind") await remind(pool, id, v);
          else throw new Problem(404, "Not found");
          return send(res, 200, { ok: true });
        }
      }
      if (route === "POST /api/retry-step") return send(res, 200, { retried: await retryStep(pool, text((await json(req)).step)) });
      if (route === "POST /api/payments") {
        await setPayments(pool, (await json(req)).up === true);
        return send(res, 200, { ok: true });
      }
      if (route === "POST /api/reset") {
        await seed(pool);
        return send(res, 200, { ok: true });
      }
      throw new Problem(404, "Not found");
    } catch (e) {
      if (e instanceof Problem) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "Something went wrong on the server" });
    }
  });
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const pool = connect();
  await seed(pool);
  const tick = () => runDue(pool).catch((e) => console.error(e)).finally(() => setTimeout(tick, 700));
  tick();
  createApp(pool).listen(Number(process.env.PORT ?? 8080));
}

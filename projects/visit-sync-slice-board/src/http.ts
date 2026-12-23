import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { load, pool, reset } from "./db.ts";
import { apply, measure, meets, project, Refused, SITES, update, type Action, type SliceId } from "./rules.ts";

async function state() {
  const { events, slices, decisions } = await load();
  const rows = project(events, slices);
  return {
    sites: SITES,
    slices: slices.map((s) => {
      const value = measure(events, slices, s.id);
      return { ...s, value, met: meets(s, value) };
    }),
    totals: {
      events: events.length,
      repeats: events.length - new Set(events.map((e) => e.eventId)).size,
      missing: rows.filter((r) => r.problem === "missing").length,
      wrong: rows.filter((r) => r.problem === "wrong_day" || r.problem === "cancelled_still_listed").length,
      unflagged: rows.filter((r) => r.problem === "unflagged").length,
    },
    problems: rows.filter((r) => r.problem || r.flagged),
    decisions,
    update: update(events, slices),
  };
}

async function act(id: SliceId, action: Action) {
  const c = await pool.connect();
  try {
    await c.query("begin");
    await c.query("select pg_advisory_xact_lock(1)");
    const { events, slices } = await load(c);
    const result = apply(events, slices, id, action);
    for (const [i, s] of result.slices.entries()) await c.query("update slices set body = $2 where position = $1", [i, JSON.stringify(s)]);
    if (result.log) await c.query("insert into decisions (entry) values ($1)", [result.log]);
    await c.query("commit");
  } catch (e) {
    await c.query("rollback");
    throw e;
  } finally {
    c.release();
  }
}

async function body(req: IncomingMessage): Promise<Action> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4096) throw new Refused("bad_request", "Body too large.");
  }
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object") return parsed as Action;
  } catch {
    // falls through to the refusal below
  }
  throw new Refused("bad_request", "Send a JSON object.");
}

const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript"],
  "/app.css": ["app.css", "text/css"],
};

export const server = createServer(async (req: IncomingMessage, res: ServerResponse) => {
  const send = (status: number, data: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(data));
  };
  const path = (req.url ?? "/").split("?")[0];
  try {
    if (path === "/health") {
      await pool.query("select 1");
      return send(200, { status: "ok" });
    }
    if (req.method === "GET" && path === "/api/state") return send(200, await state());
    if (req.method === "POST" && path === "/api/reset") {
      await reset();
      return send(200, await state());
    }
    const m = path.match(/^\/api\/slices\/([a-z]+)$/);
    if (req.method === "POST" && m) {
      await act(m[1] as SliceId, await body(req));
      return send(200, await state());
    }
    const file = req.method === "GET" ? FILES[path] : undefined;
    if (file) {
      const data = await readFile(new URL(`../public/${file[0]}`, import.meta.url));
      res.writeHead(200, { "content-type": file[1] });
      return res.end(data);
    }
    send(404, { error: "not_found" });
  } catch (e) {
    if (e instanceof Refused) return send(e.code === "bad_request" ? 400 : 409, { error: e.code, message: e.message });
    console.error(e);
    send(500, { error: "server_error", message: "Something failed on the server." });
  }
});

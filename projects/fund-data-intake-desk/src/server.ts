import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { query } from "./api.js";
import { audit, pool, reset, scoped } from "./db.js";
import { acceptColumns, addRatesAndReplay, deliver } from "./intake.js";
import { rpc } from "./mcp.js";
import { CLIENTS, FILES } from "./seed.js";

const STATIC: Record<string, [string, string]> = {
  "/": ["../public/index.html", "text/html; charset=utf-8"],
  "/app.js": ["client/app.js", "text/javascript"],
};

async function body(req: IncomingMessage): Promise<Record<string, any>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 20_000) throw new Error("Request is too large");
  }
  return raw ? JSON.parse(raw) : {};
}

export async function state(client: string) {
  return scoped({ client, role: "analyst" }, async (c) => ({
    funds: (await c.query(
      `SELECT f.name, f.nav_usd::float8 AS nav, coalesce(sum(amount_usd) FILTER (WHERE kind='call'),0)::float8 AS paid,
         coalesce(sum(amount_usd) FILTER (WHERE kind='distribution'),0)::float8 AS dist
       FROM funds f LEFT JOIN cashflows cf ON cf.fund_id = f.id GROUP BY f.id ORDER BY f.id`)).rows,
    deliveries: (await c.query("SELECT id, file_name, status, contract_version, added, unchanged, revised, held, note FROM deliveries ORDER BY id DESC LIMIT 8")).rows,
    quarantine: (await c.query("SELECT txn_id, reason FROM quarantine ORDER BY txn_id")).rows,
    investors: (await c.query("SELECT ref, name, erased_at IS NOT NULL AS erased FROM investors ORDER BY ref")).rows,
    usage: (await c.query("SELECT field, deprecated, calls FROM field_usage ORDER BY deprecated DESC, calls DESC, field")).rows,
    audit: (await c.query("SELECT actor, action, rows, to_char(at, 'HH24:MI:SS') AS at FROM audit_log ORDER BY id DESC LIMIT 10")).rows,
  }));
}

async function route(req: IncomingMessage, url: URL): Promise<unknown> {
  const client = url.searchParams.get("client") ?? "alder";
  if (!(client in CLIENTS)) throw new Error("Unknown client");
  if (req.method === "GET" && url.pathname === "/api/state") return state(client);
  if (req.method !== "POST") return undefined;
  const b = await body(req);
  switch (url.pathname) {
    case "/api/deliveries": {
      const file = FILES[String(b.sample)];
      if (!file) throw new Error("Unknown sample file");
      // The sample files belong to one client; row-level security would reject their funds for any other.
      return deliver("alder", file.name, file.body);
    }
    case "/api/accept": return acceptColumns("alder", Number(b.id));
    case "/api/replay": return addRatesAndReplay("alder");
    case "/api/erase":
      return scoped({ client, role: "analyst" }, async (c) => {
        const r = await c.query("UPDATE investors SET name = NULL, erased_at = now() WHERE ref = $1 AND erased_at IS NULL", [String(b.ref)]);
        await audit(c, { client, role: "analyst" }, `erase investor ${String(b.ref).slice(0, 10)}`, r.rowCount ?? 0);
        return { erased: r.rowCount };
      });
    case "/api/reset": await reset(); return { ok: true };
    case "/graphql": return query(client, String(b.query ?? ""));
    case "/mcp": return rpc(client, b);
    default: return undefined;
  }
}

async function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://local");
  const send = (code: number, type: string, data: string | Buffer) => {
    res.writeHead(code, { "content-type": type, "x-content-type-options": "nosniff", "cache-control": "no-store" });
    res.end(data);
  };
  const json = (code: number, data: unknown) => send(code, "application/json", JSON.stringify(data));
  try {
    if (url.pathname === "/health") {
      await pool.query("SELECT 1");
      return json(200, { status: "ok" });
    }
    const file = STATIC[url.pathname];
    if (req.method === "GET" && file) return send(200, file[1], await readFile(new URL(file[0], import.meta.url)));
    const out = await route(req, url);
    if (out === undefined) return json(404, { error: "Not found" });
    if (out === null) return send(202, "application/json", "");
    json(200, out);
  } catch (e) {
    console.error(e);
    json(400, { error: (e as Error).message });
  }
}

await reset();
const port = Number(process.env.PORT ?? 8080);
createServer(handle).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));

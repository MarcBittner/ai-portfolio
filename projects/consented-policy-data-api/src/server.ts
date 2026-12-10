import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { auditLog, editLogAsApiRole, grant, READ_SQL, readPolicy, Refused, revoke, tamper } from "./api.ts";
import { BUSINESSES, CONSUMERS, FIELDS } from "./data.ts";
import { openDb, seed } from "./db.ts";
import { proposeScope } from "./scope.ts";

export async function makeServer() {
  const db = await openDb();
  const page = await readFile(new URL("../public/index.html", import.meta.url));

  async function body(req: IncomingMessage): Promise<any> {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4000) throw new Refused(413, "request too large");
    }
    try {
      return JSON.parse(raw || "{}") ?? {};
    } catch {
      throw new Refused(400, "body is not JSON");
    }
  }

  function send(res: ServerResponse, status: number, data: unknown) {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(data));
  }

  // Shared public demo: start over before the log grows without bound.
  async function trim() {
    const n = (await db.query<{ n: number }>("select count(*)::int as n from access_log")).rows[0].n;
    if (n > 500) await seed(db);
  }

  return createServer(async (req, res) => {
    try {
      const { pathname } = new URL(req.url ?? "/", "http://x");
      if (req.method === "GET") {
        if (pathname === "/") {
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          return res.end(page);
        }
        if (pathname === "/health") return send(res, 200, { ok: true });
        if (pathname === "/api/catalog")
          return send(res, 200, { fields: FIELDS, businesses: BUSINESSES, consumers: CONSUMERS.map(({ id, name }) => ({ id, name })), sql: READ_SQL });
        if (pathname === "/api/audit") return send(res, 200, await auditLog(db));
        const m = pathname.match(/^\/v1\/consumers\/([\w-]+)\/policy$/);
        if (m) {
          const key = req.headers.authorization?.match(/^Bearer demo_([\w-]+)$/)?.[1] ?? "";
          await trim();
          return send(res, 200, await readPolicy(db, key, m[1]));
        }
      }
      if (req.method === "POST") {
        const b = await body(req);
        await trim();
        if (pathname === "/api/scope") return send(res, 200, await proposeScope(String(b.business), String(b.request ?? "")));
        if (pathname === "/api/consent") return send(res, 200, await grant(db, String(b.business), String(b.consumer), b.fields));
        if (pathname === "/api/revoke") return send(res, 200, await revoke(db, String(b.business), String(b.consumer)));
        if (pathname === "/api/edit-as-api-role") return send(res, 200, await editLogAsApiRole(db));
        if (pathname === "/api/tamper") return send(res, 200, await tamper(db));
        if (pathname === "/api/reset") {
          await seed(db);
          return send(res, 200, { ok: true });
        }
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof Refused) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "internal error" });
    }
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await makeServer()).listen(port, () => console.log(`listening on :${port}`));
}
